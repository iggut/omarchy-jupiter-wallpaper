# Maintainer: iggut <https://github.com/iggut>
pkgname=omarchy-solar-wallpapers
pkgver=0.3.0
pkgrel=1
pkgdesc='Procedural, Omarchy-themable 4K Solar System animated wallpapers, stills, and intros'
arch=('any')
url='https://github.com/iggut/omarchy-jupiter-wallpaper'
license=('MIT')
depends=('python' 'librsvg' 'ffmpeg')
optdepends=(
  'libva: hardware-accelerated VA-API H.264 encoding (--encoder auto|vaapi)'
  'owe: animated playback (live camera requires version 0.2.20)'
  'git: build the optional live camera'
  'meson: configure the optional live camera'
  'ninja: build the optional live camera'
  'base-devel: compile the optional live camera'
  'curl: download prebuilt Catppuccin media'
)
makedepends=('python-build' 'python-installer' 'python-setuptools' 'python-wheel')
install=omarchy-solar-wallpapers.install
source=("$url/releases/download/v$pkgver/$pkgname-$pkgver.tar.gz")
sha256sums=('bbd32857f5e715c3d3d8a3fda7b4d6ba0411ee919fe3ced8841fb3789ae29eb0')

# The checksummed release archive excludes the recipe that pins its digest.
prepare() {
  cp "$startdir/PKGBUILD" "$srcdir/$pkgname-$pkgver/"
}

build() {
  cd "$srcdir/$pkgname-$pkgver"
  python -m build --wheel --no-isolation
}

check() {
  cd "$srcdir/$pkgname-$pkgver"
  PYTHONPATH=. python -m unittest discover -s tests -v
}

package() {
  cd "$srcdir/$pkgname-$pkgver"
  python -m installer --prefix=/usr --destdir="$pkgdir" dist/*.whl
  install -Dm755 hooks/theme-set.d/50-solar-wallpapers \
    "$pkgdir/usr/share/omarchy-solar-wallpapers/hooks/50-solar-wallpapers"
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
  local live_dir="$pkgdir/usr/share/$pkgname/live"
  install -Dm755 live/{build,enable,launch,setup} -t "$live_dir/"
  install -Dm644 live/{*.py,*.h,*.glsl,*.patch,*.sha256,README.md} -t "$live_dir/"
  ln -s "../share/$pkgname/live/setup" "$pkgdir/usr/bin/omarchy-solar-live"
  local docdir="$pkgdir/usr/share/doc/$pkgname"
  install -Dm644 README.md LICENSE "$startdir/PKGBUILD" -t "$docdir/"
  install -Dm644 live/README.md "$docdir/live/README.md"
  install -Dm644 docs/STYLE_GUIDE.md docs/PLANET_SPECS.md docs/THEMING.md \
    -t "$docdir/docs/"
  install -Dm644 docs/previews/*.png docs/previews/*.webp -t "$docdir/docs/previews/"
  install -Dm644 docs/previews/guide/*.{png,webp} -t "$docdir/docs/previews/guide/"
}
