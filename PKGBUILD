# Maintainer: iggut <https://github.com/iggut>
pkgname=omarchy-solar-wallpapers
pkgver=0.1.0
pkgrel=1
pkgdesc='Procedural, Omarchy-themable 4K Solar System animated wallpapers, stills, and intros'
arch=('any')
url='https://github.com/iggut/omarchy-jupiter-wallpaper'
license=('MIT')
depends=('python' 'librsvg' 'ffmpeg')
optdepends=(
  'libva: hardware-accelerated VA-API H.264 encoding (--encoder auto|vaapi)'
  'owe: animated video wallpaper playback on Omarchy'
)
makedepends=('python-build' 'python-installer' 'python-setuptools' 'python-wheel')
install=omarchy-solar-wallpapers.install
source=("$pkgname-$pkgver.tar.gz::$url/archive/refs/tags/v$pkgver.tar.gz")
# Pin the release tarball SHA-256 checksum when tagging v0.1.0.
sha256sums=('SKIP')

_srcroot() {
  if [[ -d "$srcdir/omarchy-jupiter-wallpaper-$pkgver" ]]; then
    printf '%s\n' "$srcdir/omarchy-jupiter-wallpaper-$pkgver"
  else
    printf '%s\n' "$srcdir/$pkgname-$pkgver"
  fi
}

build() {
  cd "$(_srcroot)"
  python -m build --wheel --no-isolation
}

check() {
  cd "$(_srcroot)"
  PYTHONPATH=. python -m unittest discover -s tests -v
}

package() {
  cd "$(_srcroot)"
  python -m installer --destdir="$pkgdir" dist/*.whl
  install -Dm755 hooks/theme-set.d/50-solar-wallpapers \
    "$pkgdir/usr/share/omarchy-solar-wallpapers/hooks/50-solar-wallpapers"
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
  local docdir="$pkgdir/usr/share/doc/$pkgname"
  install -Dm644 README.md LICENSE PKGBUILD -t "$docdir/"
  install -Dm644 docs/STYLE_GUIDE.md docs/PLANET_SPECS.md docs/THEMING.md \
    -t "$docdir/docs/"
  install -Dm644 docs/previews/*.png docs/previews/*.webp -t "$docdir/docs/previews/"
}
