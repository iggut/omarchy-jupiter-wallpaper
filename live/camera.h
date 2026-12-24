// Included by OWE's mpv.c. The GL objects belong to its single renderer context.
#define SOLAR_RENDER
#include "solar.h"
#include <time.h>

static struct {
    GLuint texture, frame, program, vao;
    int current, target;
    double position, last, pts;
    char atlas[PATH_MAX];
} camera;

static double camera_now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}

static void camera_free(void) {
    glDeleteTextures(1, &camera.texture);
    glDeleteFramebuffers(1, &camera.frame);
    glDeleteVertexArrays(1, &camera.vao);
    if (camera.program) glDeleteProgram(camera.program);
    memset(&camera, 0, sizeof camera);
}

static bool camera_init(void) {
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
        GLint ok;
        glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
        if (!ok) {
            char log[512];
            glGetShaderInfoLog(shader, sizeof log, NULL, log);
            OWE_ERROR("Solar shader: %s", log);
            glDeleteShader(shader);
            return false;
        }
        glAttachShader(camera.program, shader);
        glDeleteShader(shader);
    }
    glLinkProgram(camera.program);
    GLint linked;
    glGetProgramiv(camera.program, GL_LINK_STATUS, &linked);
    if (!linked) return false;
    glGenVertexArrays(1,&camera.vao);
    glGenTextures(1,&camera.texture);
    glBindTexture(GL_TEXTURE_2D,camera.texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,6400,3840,0,GL_RGBA,GL_UNSIGNED_BYTE,NULL);
    glGenFramebuffers(1,&camera.frame);
    glBindFramebuffer(GL_FRAMEBUFFER,camera.frame);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,camera.texture,0);
    bool ok = glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE;
    glBindFramebuffer(GL_FRAMEBUFFER,0);
    glBindTexture(GL_TEXTURE_2D,0);
    return ok;
}

static void camera_tick(void) {
    double now = camera_now();
    double dt = fmin(.08, fmax(0.,now-camera.last));
    camera.last = now;
    if (camera.current != camera.target) {
        camera.position = fmax(0., camera.position - dt/1.22);
        if (!camera.position) camera.current = camera.target;
    } else if (camera.current != 9) {
        camera.position = fmin(1.,camera.position + dt/1.55);
    }
}

static void camera_draw(int dest, int width, int height, bool flip) {
    camera_tick();
    int i = camera.current == 9 ? 0 : camera.current-1;
    const struct orbit *o = &orbits[i];
    double a = M_PI * (o->phase/180. + 2.*o->turns*fmod(camera.pts,PERIOD)/PERIOD);
    double z = o->distance*sin(a), x = o->distance*cos(a), y = z*tilt_y;
    double scale = CAMERA_Z/(CAMERA_Z-z), r = ROLL*M_PI/180.;
    double ax = 2*(SUN_X + scale*(x*cos(r)-y*sin(r)));
    double ay = 2*(SUN_Y + scale*(x*sin(r)+y*cos(r)));
    double t = camera.position;
    double u = t*t*t*(10.+t*(-15.+6.*t));
    double ratio = o->portrait/(scale*o->radius), zoom = pow(ratio,u);
    glBindFramebuffer(GL_FRAMEBUFFER,dest);
    glViewport(0,0,width,height);
    glDisable(GL_BLEND);
    glDisable(GL_SCISSOR_TEST);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D,camera.texture);
    glUseProgram(camera.program);
#define LOC(name) glGetUniformLocation(camera.program, name)
    glUniform1i(LOC("atlas"),0);
    glUniform1i(LOC("flip"),flip);
    glUniform2f(LOC("outputSize"),width,height);
    glUniform2f(LOC("anchor"),ax,ay);
    glUniform2f(LOC("center"),(ax-1920)*(1.-u),(ay-1080)*(1.-u));
    glUniform2f(LOC("tile"),640+1280*(i%2)+(i<6 ? 3840 : 0),640+(i<6 ? 1280*(i/2) : 2160));
    glUniform1f(LOC("progress"),u);
    glUniform1f(LOC("zoom"),zoom);
    glUniform1f(LOC("portraitScale"),zoom/ratio);
#undef LOC
    glBindVertexArray(camera.vao);
    glDrawArrays(GL_TRIANGLES,0,3);
    glBindVertexArray(0);
    glUseProgram(0);
    glBindTexture(GL_TEXTURE_2D,0);
}
