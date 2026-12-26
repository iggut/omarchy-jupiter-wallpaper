// Zero-atlas, VSync-rate 2-slot cinematic live camera engine.
// Included by OWE's src/render/mpv.c after struct owe_mpv and helper functions.
#define SOLAR_RENDER
#include "solar.h"
#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>
#include <libavutil/imgutils.h>
#include <libswscale/swscale.h>
#include <pthread.h>
#include <stdint.h>
#include <time.h>

static int property_size(const mpv_event_property *property);
void owe_mpv_set_paused(struct owe_mpv *m, bool paused);

enum cam_state {
    CAM_OFF = 0,
    CAM_STEADY,
    CAM_TO_OVERVIEW,
    CAM_TO_PLANET,
};

struct cam_fbo {
    GLuint tex, fbo;
    int w, h;
};

struct cam_aux {
    mpv_handle *handle;
    mpv_render_context *ctx;
    char path[PATH_MAX];
    int view;
    int repeats;
    double copy_length;
    int video_w, video_h;
    bool is_crop;
    bool file_loaded;
    bool has_frame;
    bool eof;
    bool dirty;
    bool rendered;
    bool synced;
    bool paused;
    double pts;
    double target_pts;
    double start_time;
    double last_speed;
};

struct cam_locs {
    GLint overview_tex, portrait_tex, backdrop_tex;
    GLint overview_size, portrait_size, backdrop_size, output_size;
    GLint anchor, center, zoom, progress, portrait_scale;
    GLint globe_shape, portrait_ready, portrait_crop, has_backdrop, flip;
};

static struct {
    GLuint program, vao;
    GLuint backdrop_tex;
    int backdrop_w, backdrop_h, backdrop_view;
    struct cam_locs loc;
    struct cam_fbo overview_fbo, portrait_fbo;
    enum cam_state state;
    int current, target, swoop_from;
    int primary_view;
    bool primary_crop;
    bool primary_dirty;
    bool primary_rendered;
    double primary_pts;
    double position;
    double last_tick;
    double clock_base, clock_time;
    double wait_started;
    bool wait_timed_out;
    bool paused;
    char loops_dir[PATH_MAX];
    struct cam_aux aux;
} camera;

static double camera_now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}

static double camera_wrap(double v) {
    double r = fmod(v, (double)PERIOD);
    return r < 0.0 ? r + (double)PERIOD : r;
}

static double camera_pts_diff(double a, double b) {
    return remainder(a - b, (double)PERIOD);
}

static double camera_clock(void) {
    double now = camera_now();
    double t = camera.paused ? camera.clock_base : (camera.clock_base + (now - camera.clock_time));
    return camera_wrap(t);
}

static void camera_anchor_clock(double pts) {
    camera.clock_base = camera_wrap(pts);
    camera.clock_time = camera_now();
}

static void camera_fbo_free(struct cam_fbo *fb) {
    if (fb->tex) glDeleteTextures(1, &fb->tex);
    if (fb->fbo) glDeleteFramebuffers(1, &fb->fbo);
    memset(fb, 0, sizeof *fb);
}

static bool camera_fbo_ensure(struct cam_fbo *fb, int w, int h) {
    if (w <= 0 || h <= 0) return false;
    if (fb->fbo && fb->w == w && fb->h == h) return true;
    camera_fbo_free(fb);
    glGenTextures(1, &fb->tex);
    glBindTexture(GL_TEXTURE_2D, fb->tex);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
    glGenFramebuffers(1, &fb->fbo);
    glBindFramebuffer(GL_FRAMEBUFFER, fb->fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, fb->tex, 0);
    bool ok = glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE;
    glBindFramebuffer(GL_FRAMEBUFFER, 0);
    glBindTexture(GL_TEXTURE_2D, 0);
    if (!ok) {
        camera_fbo_free(fb);
        return false;
    }
    fb->w = w;
    fb->h = h;
    return true;
}

struct cam_bg_job {
    char path[PATH_MAX];
    int view;
    uint64_t gen;
};

// Kept outside `camera` so memset(&camera, 0, ...) never clobbers the mutex.
static struct {
    pthread_mutex_t mu;
    uint64_t gen;
    int requested_view;
    int ready_view;
    uint8_t *rgba;
    int w, h;
} bg_loader = { .mu = PTHREAD_MUTEX_INITIALIZER };

static void camera_backdrop_free(void) {
    if (camera.backdrop_tex) {
        glDeleteTextures(1, &camera.backdrop_tex);
        camera.backdrop_tex = 0;
    }
    camera.backdrop_w = 0;
    camera.backdrop_h = 0;
    camera.backdrop_view = 0;
}

static void camera_backdrop_cancel(void) {
    pthread_mutex_lock(&bg_loader.mu);
    ++bg_loader.gen;
    bg_loader.requested_view = 0;
    bg_loader.ready_view = 0;
    free(bg_loader.rgba);
    bg_loader.rgba = NULL;
    bg_loader.w = 0;
    bg_loader.h = 0;
    pthread_mutex_unlock(&bg_loader.mu);
}

static void *camera_backdrop_worker(void *arg) {
    struct cam_bg_job *job = arg;
    AVFormatContext *fmt = NULL;
    AVCodecContext *dec = NULL;
    struct SwsContext *sws = NULL;
    AVPacket *pkt = NULL;
    AVFrame *frame = NULL;
    uint8_t *rgba = NULL;
    int w = 0, h = 0;
    bool ok = false;

    if (avformat_open_input(&fmt, job->path, NULL, NULL) < 0) goto done;
    if (avformat_find_stream_info(fmt, NULL) < 0) goto done;
    int stream_idx = av_find_best_stream(fmt, AVMEDIA_TYPE_VIDEO, -1, -1, NULL, 0);
    if (stream_idx < 0) goto done;
    AVStream *st = fmt->streams[stream_idx];
    const AVCodec *codec = avcodec_find_decoder(st->codecpar->codec_id);
    if (!codec) goto done;
    dec = avcodec_alloc_context3(codec);
    if (!dec) goto done;
    if (avcodec_parameters_to_context(dec, st->codecpar) < 0) goto done;
    if (avcodec_open2(dec, codec, NULL) < 0) goto done;

    pkt = av_packet_alloc();
    frame = av_frame_alloc();
    if (!pkt || !frame) goto done;

    bool got_frame = false;
    while (av_read_frame(fmt, pkt) >= 0) {
        if (pkt->stream_index == stream_idx) {
            if (avcodec_send_packet(dec, pkt) == 0 && avcodec_receive_frame(dec, frame) == 0) {
                got_frame = true;
                av_packet_unref(pkt);
                break;
            }
        }
        av_packet_unref(pkt);
    }
    if (!got_frame) {
        avcodec_send_packet(dec, NULL);
        if (avcodec_receive_frame(dec, frame) == 0) got_frame = true;
    }
    if (!got_frame || frame->width <= 0 || frame->height <= 0) goto done;

    w = frame->width;
    h = frame->height;
    int stride = w * 4;
    rgba = malloc((size_t)stride * (size_t)h);
    if (!rgba) goto done;
    sws = sws_getContext(w, h, (enum AVPixelFormat)frame->format, w, h, AV_PIX_FMT_RGBA, SWS_BILINEAR, NULL, NULL, NULL);
    if (!sws) goto done;
    uint8_t *dst_data[4] = { rgba, NULL, NULL, NULL };
    int dst_linesize[4] = { stride, 0, 0, 0 };
    sws_scale(sws, (const uint8_t *const *)frame->data, frame->linesize, 0, h, dst_data, dst_linesize);
    ok = true;

done:
    if (sws) sws_freeContext(sws);
    if (frame) av_frame_free(&frame);
    if (pkt) av_packet_free(&pkt);
    if (dec) avcodec_free_context(&dec);
    if (fmt) avformat_close_input(&fmt);

    pthread_mutex_lock(&bg_loader.mu);
    if (ok && bg_loader.gen == job->gen) {
        free(bg_loader.rgba);
        bg_loader.rgba = rgba;
        bg_loader.w = w;
        bg_loader.h = h;
        bg_loader.ready_view = job->view;
        rgba = NULL;
    } else if (!ok && bg_loader.gen == job->gen) {
        bg_loader.requested_view = 0;
        OWE_WARN("Solar backdrop failed to load for view=%d (%s)", job->view, job->path);
    }
    pthread_mutex_unlock(&bg_loader.mu);

    free(rgba);
    free(job);
    return NULL;
}

static void camera_backdrop_request(int view) {
    if (view < 1 || view > 8 || !camera.loops_dir[0]) return;
    if (camera.backdrop_tex && camera.backdrop_view == view) return;

    pthread_mutex_lock(&bg_loader.mu);
    if (bg_loader.requested_view == view) {
        pthread_mutex_unlock(&bg_loader.mu);
        return;
    }
    uint64_t gen = ++bg_loader.gen;
    bg_loader.requested_view = view;
    bg_loader.ready_view = 0;
    free(bg_loader.rgba);
    bg_loader.rgba = NULL;
    bg_loader.w = 0;
    bg_loader.h = 0;
    pthread_mutex_unlock(&bg_loader.mu);

    struct cam_bg_job *job = calloc(1, sizeof *job);
    if (!job) {
        pthread_mutex_lock(&bg_loader.mu);
        if (bg_loader.gen == gen) bg_loader.requested_view = 0;
        pthread_mutex_unlock(&bg_loader.mu);
        return;
    }
    int n = snprintf(job->path, sizeof job->path, "%s/.solar-portraits/%s-bg.png", camera.loops_dir, stems[view - 1]);
    if (n <= 0 || n >= (int)sizeof job->path) {
        free(job);
        pthread_mutex_lock(&bg_loader.mu);
        if (bg_loader.gen == gen) bg_loader.requested_view = 0;
        pthread_mutex_unlock(&bg_loader.mu);
        return;
    }
    job->view = view;
    job->gen = gen;

    pthread_attr_t attr;
    pthread_attr_init(&attr);
    pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);
    pthread_t tid;
    int rc = pthread_create(&tid, &attr, camera_backdrop_worker, job);
    pthread_attr_destroy(&attr);
    if (rc != 0) {
        free(job);
        pthread_mutex_lock(&bg_loader.mu);
        if (bg_loader.gen == gen) bg_loader.requested_view = 0;
        pthread_mutex_unlock(&bg_loader.mu);
    }
}

static bool camera_backdrop_poll(int view) {
    if (view < 1 || view > 8 || !camera.loops_dir[0]) return false;
    if (camera.backdrop_tex && camera.backdrop_view == view) return true;

    camera_backdrop_request(view);

    uint8_t *rgba = NULL;
    int w = 0, h = 0;
    pthread_mutex_lock(&bg_loader.mu);
    if (bg_loader.ready_view == view && bg_loader.rgba) {
        rgba = bg_loader.rgba;
        w = bg_loader.w;
        h = bg_loader.h;
        bg_loader.rgba = NULL;
        bg_loader.ready_view = 0;
    }
    pthread_mutex_unlock(&bg_loader.mu);

    if (!rgba) return false;

    camera_backdrop_free();
    glGenTextures(1, &camera.backdrop_tex);
    glBindTexture(GL_TEXTURE_2D, camera.backdrop_tex);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    GLint prev_align = 4;
    glGetIntegerv(GL_UNPACK_ALIGNMENT, &prev_align);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, rgba);
    glPixelStorei(GL_UNPACK_ALIGNMENT, prev_align);
    glBindTexture(GL_TEXTURE_2D, 0);
    free(rgba);

    camera.backdrop_w = w;
    camera.backdrop_h = h;
    camera.backdrop_view = view;
    OWE_INFO("Solar backdrop loaded view=%d (%dx%d)", view, w, h);
    return true;
}

static void camera_gl_free(void) {
    camera_backdrop_free();
    camera_fbo_free(&camera.overview_fbo);
    camera_fbo_free(&camera.portrait_fbo);
    if (camera.vao) glDeleteVertexArrays(1, &camera.vao);
    if (camera.program) glDeleteProgram(camera.program);
    camera.vao = 0;
    camera.program = 0;
}

static bool camera_gl_init(void) {
    if (camera.program) return true;
    const char *src[] = {
        "void main(){vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2); gl_Position=vec4(2.*p-1.,0.,1.);}",
#include "shader.inc"
    };
    const char *header = epoxy_is_desktop_gl() ? "#version 150\n" :
        "#version 300 es\nprecision highp float;\n";
    camera.program = glCreateProgram();
    for (int i = 0; i < 2; ++i) {
        GLuint shader = glCreateShader(i ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER);
        const char *parts[] = {header, src[i]};
        glShaderSource(shader, 2, parts, NULL);
        glCompileShader(shader);
        GLint ok = 0;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
        if (!ok) {
            char log[512];
            glGetShaderInfoLog(shader, sizeof log, NULL, log);
            OWE_ERROR("Solar shader: %s", log);
            glDeleteShader(shader);
            camera_gl_free();
            return false;
        }
        glAttachShader(camera.program, shader);
        glDeleteShader(shader);
    }
    glLinkProgram(camera.program);
    GLint linked = 0;
    glGetProgramiv(camera.program, GL_LINK_STATUS, &linked);
    if (!linked) {
        camera_gl_free();
        return false;
    }
    glGenVertexArrays(1, &camera.vao);
    camera.loc.overview_tex   = glGetUniformLocation(camera.program, "overviewTex");
    camera.loc.portrait_tex   = glGetUniformLocation(camera.program, "portraitTex");
    camera.loc.backdrop_tex   = glGetUniformLocation(camera.program, "backdropTex");
    camera.loc.overview_size  = glGetUniformLocation(camera.program, "overviewSize");
    camera.loc.portrait_size  = glGetUniformLocation(camera.program, "portraitSize");
    camera.loc.backdrop_size  = glGetUniformLocation(camera.program, "backdropSize");
    camera.loc.output_size    = glGetUniformLocation(camera.program, "outputSize");
    camera.loc.anchor         = glGetUniformLocation(camera.program, "anchor");
    camera.loc.center         = glGetUniformLocation(camera.program, "center");
    camera.loc.zoom           = glGetUniformLocation(camera.program, "zoom");
    camera.loc.progress       = glGetUniformLocation(camera.program, "progress");
    camera.loc.portrait_scale = glGetUniformLocation(camera.program, "portraitScale");
    camera.loc.globe_shape    = glGetUniformLocation(camera.program, "globeShape");
    camera.loc.portrait_ready = glGetUniformLocation(camera.program, "portraitReady");
    camera.loc.portrait_crop  = glGetUniformLocation(camera.program, "portraitCrop");
    camera.loc.has_backdrop   = glGetUniformLocation(camera.program, "hasBackdrop");
    camera.loc.flip           = glGetUniformLocation(camera.program, "flip");
    return true;
}

static void camera_aux_free(void) {
    if (camera.aux.ctx) {
        owe_app_t *app = owe_app_get();
        if (app && app->egl) owe_egl_make_current(app->egl);
        mpv_render_context_set_update_callback(camera.aux.ctx, NULL, NULL);
        mpv_render_context_free(camera.aux.ctx);
    }
    if (camera.aux.handle) {
        mpv_set_wakeup_callback(camera.aux.handle, NULL, NULL);
        mpv_destroy(camera.aux.handle);
    }
    memset(&camera.aux, 0, sizeof camera.aux);
}

static void camera_free(void) {
    camera_backdrop_cancel();
    camera_aux_free();
    camera_gl_free();
    memset(&camera, 0, sizeof camera);
}

static bool camera_aux_open(struct owe_mpv *m, int view) {
    camera_aux_free();
    char stream[PATH_MAX];
    bool is_crop = false;
    if (!solar_stream_path(camera.loops_dir, view, stream, sizeof stream, &is_crop)) {
        OWE_ERROR("Solar aux: missing stream for view %d", view);
        return false;
    }

    const char *vendor = (const char *)glGetString(GL_VENDOR);
    const char *renderer = (const char *)glGetString(GL_RENDERER);
    mpv_handle *h = mpv_create();
    if (!h) return false;
    mpv_request_log_messages(h, "warn");
    set_opt(h, "vo", "libmpv");
    const char *hwdec_override = getenv("OWE_HWDEC");
    set_opt(h, "hwdec", hwdec_override && *hwdec_override ? hwdec_override : default_hwdec(vendor, renderer));
    set_opt(h, "audio-display", "no");
    set_opt(h, "audio-fallback-to-null", "yes");
    set_opt(h, "mute", "yes");
    set_opt(h, "sub", "no");
    set_opt(h, "sid", "no");
    set_opt(h, "loop-file", "inf");
    set_opt(h, "keep-open", "yes");
    set_opt(h, "interpolation", "no");
    set_opt(h, "profile", "fast");
    set_opt(h, "scale", "bilinear");
    set_opt(h, "cscale", "bilinear");
    set_opt(h, "dscale", "hermite");
    set_opt(h, "correct-downscaling", "yes");
    set_opt(h, "framedrop", "no");
    set_opt(h, "panscan", "1.0");
    set_opt(h, "config", "no");
    set_opt(h, "terminal", "no");
    set_opt(h, "osc", "no");
    set_opt(h, "load-scripts", "no");
    set_opt(h, "load-auto-profiles", "no");
    set_opt(h, "load-commands", "no");
    set_opt(h, "load-console", "no");
    set_opt(h, "load-context-menu", "no");
    set_opt(h, "load-positioning", "no");
    set_opt(h, "load-select", "no");
    set_opt(h, "load-stats-overlay", "no");
    set_opt(h, "ytdl", "no");
    set_opt(h, "idle", "yes");
    set_opt(h, "demuxer-max-bytes", "16MiB");
    set_opt(h, "demuxer-max-back-bytes", "0");
    set_opt(h, "demuxer-readahead-secs", "1");
    set_opt(h, "hwdec-extra-frames", "2");
    set_opt(h, "video-sync", "audio");
    const char *interop = default_hwdec_interop(vendor, renderer, hwdec_override);
    if (interop) set_opt(h, "gpu-hwdec-interop", interop);
    set_extra_options(h);

    if (mpv_initialize(h) < 0) {
        mpv_destroy(h);
        return false;
    }

    mpv_opengl_init_params gl_params = { .get_proc_address = get_proc_address, .get_proc_address_ctx = m };
    mpv_render_param rparams[4] = {
        { .type = MPV_RENDER_PARAM_API_TYPE, .data = (void *)MPV_RENDER_API_TYPE_OPENGL },
        { .type = MPV_RENDER_PARAM_OPENGL_INIT_PARAMS, .data = &gl_params },
        { .type = MPV_RENDER_PARAM_WL_DISPLAY, .data = owe_wayland_display(m->wl) },
        { .type = MPV_RENDER_PARAM_INVALID, .data = NULL },
    };
    mpv_render_context *ctx = NULL;
    if (mpv_render_context_create(&ctx, h, rparams) < 0) {
        mpv_destroy(h);
        return false;
    }
    mpv_render_context_set_update_callback(ctx, on_render_update, m);
    mpv_set_wakeup_callback(h, on_mpv_wakeup, m);
    mpv_observe_property(h, 1, "eof-reached", MPV_FORMAT_FLAG);
    mpv_observe_property(h, 2, "dwidth", MPV_FORMAT_INT64);
    mpv_observe_property(h, 3, "dheight", MPV_FORMAT_INT64);
    mpv_observe_property(h, 5, "time-pos", MPV_FORMAT_DOUBLE);

    double target_pts = camera_wrap(camera_clock() + 0.14);
    char start_opt[32];
    snprintf(start_opt, sizeof start_opt, "%.3f", target_pts);
    mpv_set_property_string(h, "start", start_opt);
    mpv_set_property_string(h, "pause", "yes");

    int copies = 1;
    double length = loop_copy_length(stream);
    char *edl = (length > 0.0) ? loop_edl(stream, &copies) : NULL;
    const char *cmd[] = { "loadfile", edl ? edl : stream, "replace", NULL };
    int rc = mpv_command(h, cmd);
    free(edl);
    if (rc < 0) {
        mpv_render_context_set_update_callback(ctx, NULL, NULL);
        mpv_render_context_free(ctx);
        mpv_set_wakeup_callback(h, NULL, NULL);
        mpv_destroy(h);
        return false;
    }

    camera.aux.handle = h;
    camera.aux.ctx = ctx;
    snprintf(camera.aux.path, sizeof camera.aux.path, "%s", stream);
    camera.aux.view = view;
    camera.aux.repeats = copies;
    camera.aux.copy_length = copies > 1 ? length : 0.0;
    camera.aux.is_crop = is_crop;
    camera.aux.paused = true;
    camera.aux.target_pts = target_pts;
    camera.aux.pts = target_pts;
    camera.aux.start_time = camera_now();
    camera.aux.last_speed = 1.0;
    camera.aux.dirty = true;
    if (is_crop && view >= 1 && view <= 8) {
        camera_backdrop_request(view);
    }
    OWE_INFO("Solar aux pre-warm view=%d crop=%d start=%.3f", view, is_crop, target_pts);
    return true;
}

static void camera_swap_slots(struct owe_mpv *m) {
    mpv_handle *tmp_h = m->handle;
    m->handle = camera.aux.handle;
    camera.aux.handle = tmp_h;

    mpv_render_context *tmp_c = m->ctx;
    m->ctx = camera.aux.ctx;
    camera.aux.ctx = tmp_c;

    int tmp_rep = m->repeats;
    m->repeats = camera.aux.repeats;
    camera.aux.repeats = tmp_rep;

    double tmp_len = m->copy_length;
    m->copy_length = camera.aux.copy_length;
    camera.aux.copy_length = tmp_len;

    int tmp_w = m->video_w, tmp_h_v = m->video_h;
    m->video_w = camera.aux.video_w;
    m->video_h = camera.aux.video_h;
    camera.aux.video_w = tmp_w;
    camera.aux.video_h = tmp_h_v;

    bool tmp_fl = m->file_loaded;
    m->file_loaded = camera.aux.file_loaded;
    camera.aux.file_loaded = tmp_fl;

    bool tmp_hf = m->has_frame;
    m->has_frame = camera.aux.has_frame;
    camera.aux.has_frame = tmp_hf;

    bool tmp_eof = m->eof;
    m->eof = camera.aux.eof;
    camera.aux.eof = tmp_eof;

    int tmp_v = camera.primary_view;
    camera.primary_view = camera.aux.view;
    camera.aux.view = tmp_v;

    bool tmp_cr = camera.primary_crop;
    camera.primary_crop = camera.aux.is_crop;
    camera.aux.is_crop = tmp_cr;

    bool tmp_d = camera.primary_dirty;
    camera.primary_dirty = camera.aux.dirty;
    camera.aux.dirty = tmp_d;

    bool tmp_r = camera.primary_rendered;
    camera.primary_rendered = camera.aux.rendered;
    camera.aux.rendered = tmp_r;

    double tmp_p = camera.primary_pts;
    camera.primary_pts = camera.aux.pts;
    camera.aux.pts = tmp_p;

    m->pause_known = false;
    owe_mpv_set_paused(m, camera.paused);
    if (m->video_w > 0 && m->video_h > 0 && m->file_loaded) {
        m->ready = true;
    }
}

static bool camera_process_aux(struct owe_mpv *m) {
    (void)m;
    if (!camera.aux.handle || !camera.aux.ctx) return false;
    bool need_draw = false;
    for (;;) {
        mpv_event *ev = mpv_wait_event(camera.aux.handle, 0);
        if (ev->event_id == MPV_EVENT_NONE) break;
        if (ev->event_id == MPV_EVENT_LOG_MESSAGE) {
            log_message(ev->data);
        } else if (ev->event_id == MPV_EVENT_FILE_LOADED) {
            camera.aux.file_loaded = true;
        } else if (ev->event_id == MPV_EVENT_PROPERTY_CHANGE) {
            mpv_event_property *p = ev->data;
            if (p && p->format == MPV_FORMAT_DOUBLE && p->data && !strcmp(p->name, "time-pos")) {
                double raw = *(double *)p->data;
                if (camera.aux.copy_length > 0.0) {
                    raw = fmod(raw, camera.aux.copy_length);
                    if (camera.aux.copy_length - raw < 0.001) raw = 0.0;
                }
                camera.aux.pts = camera_wrap(raw);
            } else if (p && strcmp(p->name, "dwidth") == 0) {
                camera.aux.video_w = property_size(p);
            } else if (p && strcmp(p->name, "dheight") == 0) {
                camera.aux.video_h = property_size(p);
            } else if (p && p->format == MPV_FORMAT_FLAG && p->data && !strcmp(p->name, "eof-reached")) {
                camera.aux.eof = *(int *)p->data != 0;
            }
        } else if (ev->event_id == MPV_EVENT_END_FILE) {
            mpv_event_end_file *end = ev->data;
            if (end && end->reason == MPV_END_FILE_REASON_ERROR) {
                OWE_ERROR("Solar aux playback failed: %s", mpv_error_string(end->error));
            }
        }
    }

    owe_egl_make_current(owe_app_get()->egl);
    uint64_t flags = mpv_render_context_update(camera.aux.ctx);
    if ((flags & MPV_RENDER_UPDATE_FRAME) && camera.aux.file_loaded) {
        camera.aux.has_frame = true;
        camera.aux.dirty = true;
        need_draw = true;
    }

    // Lockstep unpause + gentle speed nudge until aux matches master solar clock.
    if (camera.aux.has_frame && !camera.paused) {
        double clk = camera_clock();
        if (camera.aux.paused) {
            double to_target = camera_pts_diff(camera.aux.target_pts, clk);
            if (to_target <= 0.01 || camera_now() - camera.aux.start_time > 0.35) {
                int zero = 0;
                mpv_set_property_async(camera.aux.handle, 0, "pause", MPV_FORMAT_FLAG, &zero);
                camera.aux.paused = false;
                if (fabs(to_target) > 0.35) {
                    double s = camera_wrap(clk);
                    mpv_set_property_async(camera.aux.handle, 0, "time-pos", MPV_FORMAT_DOUBLE, &s);
                }
            }
        } else {
            double err = camera_pts_diff(clk, camera.aux.pts);
            double speed = 1.0;
            if (fabs(err) >= 0.015) {
                speed = 1.0 + fmax(-0.06, fmin(0.06, err * 0.45));
            } else {
                camera.aux.synced = true;
            }
            if (fabs(speed - camera.aux.last_speed) > 0.005) {
                mpv_set_property_async(camera.aux.handle, 0, "speed", MPV_FORMAT_DOUBLE, &speed);
                camera.aux.last_speed = speed;
            }
        }
    }
    return need_draw;
}

static void camera_trim_idle_fbos(void) {
    if (camera.state != CAM_STEADY) return;
    if (camera.current == 9) {
        camera_fbo_free(&camera.overview_fbo);
        camera_fbo_free(&camera.portrait_fbo);
        camera_backdrop_cancel();
        camera_backdrop_free();
    } else {
        camera_fbo_free(&camera.overview_fbo);
    }
}

static void camera_fly_to(struct owe_mpv *m, int view) {
    if (view == camera.target && camera.state != CAM_OFF) return;
    camera.target = view;
    camera.last_tick = camera_now();
    camera.wait_started = camera_now();
    camera.wait_timed_out = false;
    if (view >= 1 && view <= 8) {
        camera_backdrop_request(view);
    }

    if (camera.state == CAM_STEADY) {
        if (view == camera.current) return;
        if (camera.current == 9) {
            // 9 -> T: zoom straight in while pre-warming portrait T.
            camera.swoop_from = 0;
            camera.position = 0.0;
            camera.state = CAM_TO_PLANET;
            camera_aux_open(m, view);
        } else {
            // S -> 9 or S -> T: pull back to overview first.
            camera.swoop_from = 0;
            camera.position = 1.0;
            camera.state = CAM_TO_OVERVIEW;
            camera_aux_open(m, 9);
        }
    } else if (camera.state == CAM_TO_OVERVIEW) {
        if (view == camera.current) {
            // Reverse back into current planet S.
            camera_aux_free();
            camera.state = CAM_TO_PLANET;
            camera.swoop_from = 0;
        }
        // Otherwise keep zooming out to overview; completion logic sees camera.target == T.
    } else if (camera.state == CAM_TO_PLANET) {
        if (view == 9) {
            // Pull back toward overview; aux currently holds the planet we were entering.
            if (camera.primary_view == 9) {
                camera_aux_free();
                camera.state = CAM_TO_OVERVIEW;
            }
        } else if (view != camera.aux.view) {
            // Retargeted mid-zoom: pull back to overview then swoop into new target.
            camera_aux_free();
            if (camera.primary_view == 9) {
                camera.swoop_from = camera.aux.view ? camera.aux.view : 0;
                camera_aux_open(m, view);
            } else {
                camera.state = CAM_TO_OVERVIEW;
                camera_aux_open(m, 9);
            }
        }
    }
    OWE_INFO("Solar flight %d -> %d (state=%d) at %.3f", camera.current, view, camera.state, camera_clock());
}

static void camera_anchor_for(int idx, double clk, double *ax, double *ay, double *scale_out) {
    int i = (idx >= 1 && idx <= 8) ? idx - 1 : 0;
    const struct orbit *o = &orbits[i];
    double a = M_PI * (o->phase / 180.0 + 2.0 * o->turns * camera_wrap(clk) / (double)PERIOD);
    double z = o->distance * sin(a);
    double x = o->distance * cos(a);
    double y = z * tilt_y;
    double scale = CAMERA_Z / (CAMERA_Z - z);
    double r = ROLL * M_PI / 180.0;
    if (ax) *ax = 2.0 * (SUN_X + scale * (x * cos(r) - y * sin(r)));
    if (ay) *ay = 2.0 * (SUN_Y + scale * (x * sin(r) + y * cos(r)));
    if (scale_out) *scale_out = scale;
}

static void camera_tick(struct owe_mpv *m) {
    double now = camera_now();
    double dt = fmin(0.05, fmax(0.0, now - camera.last_tick));
    camera.last_tick = now;

    if (camera.state == CAM_TO_OVERVIEW) {
        bool ready = (camera.primary_view == 9) || camera.aux.has_frame ||
                     ((now - camera.wait_started) > 0.40);
        if (!ready) return;
        camera.position = fmax(0.0, camera.position - dt / 1.22);
        if (camera.position <= 0.0) {
            if (camera.primary_view != 9 && camera.aux.has_frame && camera.aux.view == 9) {
                camera_swap_slots(m);
            }
            if (camera.target == 9) {
                camera_aux_free();
                camera.current = 9;
                camera.state = CAM_STEADY;
                camera.swoop_from = 0;
                camera_trim_idle_fbos();
            } else {
                // Begin C1 continuous planet-to-planet swoop!
                camera.swoop_from = camera.current;
                camera.current = camera.target;
                camera_aux_open(m, camera.target);
                camera.state = CAM_TO_PLANET;
                camera.position = 0.0;
            }
        }
    } else if (camera.state == CAM_TO_PLANET) {
        if (camera.target == 9 && camera.primary_view == 9) {
            camera.position = fmax(0.0, camera.position - dt / 1.22);
            if (camera.position <= 0.0) {
                camera_aux_free();
                camera.current = 9;
                camera.state = CAM_STEADY;
                camera.swoop_from = 0;
                camera_trim_idle_fbos();
            }
            return;
        }
        camera.position = fmin(1.0, camera.position + dt / 1.55);
        if (camera.position >= 1.0) {
            bool aux_ready = (camera.aux.handle && camera.aux.view == camera.target && camera.aux.has_frame);
            if (camera.primary_view == camera.target) {
                camera_aux_free();
                camera.current = camera.target;
                camera.state = CAM_STEADY;
                camera.swoop_from = 0;
                camera_trim_idle_fbos();
            } else if (aux_ready) {
                camera_swap_slots(m);
                camera_aux_free();
                camera.current = camera.target;
                camera.state = CAM_STEADY;
                camera.swoop_from = 0;
                camera_trim_idle_fbos();
            } else if (!camera.aux.handle) {
                camera.state = CAM_STEADY;
                camera.current = camera.primary_view;
                camera_trim_idle_fbos();
            } else if ((now - camera.wait_started) > 2.8) {
                // Keep waiting gently only briefly past the flight duration; bail cleanly on error.
                OWE_WARN("Solar aux timed out waiting for frame on view %d", camera.target);
                camera_aux_free();
                camera.state = CAM_STEADY;
                camera.current = camera.primary_view;
                camera_trim_idle_fbos();
            }
        }
    }
}

static bool camera_render_slot_to_fbo(mpv_render_context *ctx, struct cam_fbo *fb, int w, int h,
                                      bool *dirty, bool *rendered, mpv_render_param *base_params) {
    if (!ctx || !camera_fbo_ensure(fb, w, h)) return false;
    if (!*dirty && *rendered) return true;
    mpv_opengl_fbo target = { .fbo = fb->fbo, .w = fb->w, .h = fb->h, .internal_format = 0 };
    int top_down = 0;
    mpv_render_param params[4];
    memcpy(params, base_params, sizeof params);
    params[0].data = &target;
    params[1].data = &top_down;
    int rc = mpv_render_context_render(ctx, params);
    if (rc < 0) return false;
    *dirty = false;
    *rendered = true;
    return true;
}

static int camera_render_composite(struct owe_mpv *m, mpv_render_param *params) {
    camera_tick(m);

    // Steady-state zero-overhead fast path for 9-solar-system (and full-4K fallback solo).
    if (camera.state == CAM_STEADY && !camera.aux.handle &&
        (camera.current == 9 || !camera.primary_crop)) {
        return mpv_render_context_render(m->ctx, params);
    }

    if (!camera_gl_init()) {
        return mpv_render_context_render(m->ctx, params);
    }

    mpv_opengl_fbo *dest = params[0].data;
    int flip = *(int *)params[1].data;

    bool have_overview = false;
    bool have_portrait = false;
    bool portrait_is_crop = false;
    int portrait_view = camera.current;

    if (camera.primary_view == 9) {
        int ow = m->video_w > 0 ? m->video_w : 3840;
        int oh = m->video_h > 0 ? m->video_h : 2160;
        have_overview = camera_render_slot_to_fbo(
            m->ctx, &camera.overview_fbo, ow, oh,
            &camera.primary_dirty, &camera.primary_rendered, params);
    } else if (m->has_frame) {
        int pw = m->video_w > 0 ? m->video_w : (camera.primary_crop ? 1600 : 3840);
        int ph = m->video_h > 0 ? m->video_h : (camera.primary_crop ? 1600 : 2160);
        have_portrait = camera_render_slot_to_fbo(
            m->ctx, &camera.portrait_fbo, pw, ph,
            &camera.primary_dirty, &camera.primary_rendered, params);
        portrait_is_crop = camera.primary_crop;
        portrait_view = camera.primary_view;
    }

    if (camera.aux.handle && camera.aux.ctx && camera.aux.has_frame) {
        if (camera.aux.view == 9 && !have_overview) {
            int ow = camera.aux.video_w > 0 ? camera.aux.video_w : 3840;
            int oh = camera.aux.video_h > 0 ? camera.aux.video_h : 2160;
            have_overview = camera_render_slot_to_fbo(
                camera.aux.ctx, &camera.overview_fbo, ow, oh,
                &camera.aux.dirty, &camera.aux.rendered, params);
        } else if (camera.aux.view != 9 && !have_portrait) {
            int pw = camera.aux.video_w > 0 ? camera.aux.video_w : (camera.aux.is_crop ? 1600 : 3840);
            int ph = camera.aux.video_h > 0 ? camera.aux.video_h : (camera.aux.is_crop ? 1600 : 2160);
            have_portrait = camera_render_slot_to_fbo(
                camera.aux.ctx, &camera.portrait_fbo, pw, ph,
                &camera.aux.dirty, &camera.aux.rendered, params);
            portrait_is_crop = camera.aux.is_crop;
            portrait_view = camera.aux.view;
        }
    }

    if (!have_overview && !have_portrait) {
        return mpv_render_context_render(m->ctx, params);
    }

    int focus_view = (portrait_view >= 1 && portrait_view <= 8) ? portrait_view :
                     (camera.current >= 1 && camera.current <= 8 ? camera.current : 1);
    bool has_backdrop = false;
    if (portrait_is_crop && focus_view >= 1 && focus_view <= 8) {
        has_backdrop = camera_backdrop_poll(focus_view);
    }
    double clk = camera_clock();
    double ax = 1920.0, ay = 1080.0, scale = 1.0;
    camera_anchor_for(focus_view, clk, &ax, &ay, &scale);

    double t = camera.position;
    if (!have_overview && have_portrait) t = 1.0;
    else if (have_overview && !have_portrait && camera.state == CAM_STEADY) t = 0.0;
    double u = t * t * t * (10.0 + t * (-15.0 + 6.0 * t));

    // During a planet-to-planet swoop, glide smoothly from swoop_from's anchor to focus_view's anchor.
    double cam_ax = ax, cam_ay = ay;
    if (camera.state == CAM_TO_PLANET && camera.swoop_from >= 1 && camera.swoop_from <= 8 &&
        camera.swoop_from != focus_view) {
        double fx = ax, fy = ay;
        camera_anchor_for(camera.swoop_from, clk, &fx, &fy, NULL);
        double sw = fmin(1.0, t / 0.45);
        double su = sw * sw * (3.0 - 2.0 * sw);
        cam_ax = fx + (ax - fx) * su;
        cam_ay = fy + (ay - fy) * su;
    }

    const struct orbit *o = &orbits[focus_view - 1];
    double ratio = o->portrait / (scale * o->radius);
    double zoom = pow(ratio, u);
    double cx = (cam_ax - 1920.0) * (1.0 - u);
    double cy = (cam_ay - 1080.0) * (1.0 - u);
    double p_scale = zoom / fmax(ratio, 1e-6);

    glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)dest->fbo);
    glViewport(0, 0, dest->w, dest->h);
    glDisable(GL_BLEND);
    glDisable(GL_SCISSOR_TEST);
    glUseProgram(camera.program);

    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, have_overview ? camera.overview_fbo.tex : camera.portrait_fbo.tex);
    glActiveTexture(GL_TEXTURE1);
    glBindTexture(GL_TEXTURE_2D, have_portrait ? camera.portrait_fbo.tex : camera.overview_fbo.tex);
    glActiveTexture(GL_TEXTURE2);
    glBindTexture(GL_TEXTURE_2D, has_backdrop ? camera.backdrop_tex : (have_portrait ? camera.portrait_fbo.tex : camera.overview_fbo.tex));

    glUniform1i(camera.loc.overview_tex, 0);
    glUniform1i(camera.loc.portrait_tex, 1);
    glUniform1i(camera.loc.backdrop_tex, 2);
    glUniform2f(camera.loc.overview_size,
                (float)(have_overview ? camera.overview_fbo.w : camera.portrait_fbo.w),
                (float)(have_overview ? camera.overview_fbo.h : camera.portrait_fbo.h));
    glUniform2f(camera.loc.portrait_size,
                (float)(have_portrait ? camera.portrait_fbo.w : camera.overview_fbo.w),
                (float)(have_portrait ? camera.portrait_fbo.h : camera.overview_fbo.h));
    glUniform2f(camera.loc.backdrop_size,
                (float)(has_backdrop ? camera.backdrop_w : 3840),
                (float)(has_backdrop ? camera.backdrop_h : 2160));
    glUniform2f(camera.loc.output_size, (float)dest->w, (float)dest->h);
    glUniform2f(camera.loc.anchor, (float)cam_ax, (float)cam_ay);
    glUniform2f(camera.loc.center, (float)cx, (float)cy);
    glUniform1f(camera.loc.zoom, (float)zoom);
    glUniform1f(camera.loc.progress, (float)u);
    glUniform1f(camera.loc.portrait_scale, (float)p_scale);
    glUniform3f(camera.loc.globe_shape,
                (float)(2.0 * o->portrait),
                (float)(2.0 * o->portrait * o->oblate),
                (float)o->tilt);
    glUniform1i(camera.loc.portrait_ready, have_portrait ? 1 : 0);
    glUniform1i(camera.loc.portrait_crop, portrait_is_crop ? 1 : 0);
    glUniform1i(camera.loc.has_backdrop, has_backdrop ? 1 : 0);
    glUniform1i(camera.loc.flip, flip ? 1 : 0);

    glBindVertexArray(camera.vao);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    glBindVertexArray(0);
    glUseProgram(0);
    glActiveTexture(GL_TEXTURE2);
    glBindTexture(GL_TEXTURE_2D, 0);
    glActiveTexture(GL_TEXTURE1);
    glBindTexture(GL_TEXTURE_2D, 0);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, 0);
    return 0;
}

bool owe_mpv_animating(struct owe_mpv *m) {
    (void)m;
    return camera.state != CAM_OFF && camera.state != CAM_STEADY;
}
