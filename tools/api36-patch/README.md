# ppe-api36

Local patch of Pixel Photos Evolved 1.1.8 so its host gate accepts Android 16 (API 36).

- `patch_gate.py IN.dex OUT.dex 37 36 4`: rewrites the four `const/16 #37` literals that follow a
  `Build.VERSION.SDK_INT` read (gate methods f1079, f196, f75, f844), then fixes the dex SHA-1 and Adler-32.
- `repack.py IN.apk classes2.dex PATCHED.dex OUT.apk`: stored, aligned zip without the old v1 signature.
- Sign on the laptop: `apksigner sign --ks key/ppe-fork.p12 ...` in `~/Projects/android-lab/ppe-patch`
  (key and password stay there, never in git).

Built 2026-12-14: PixelPhotosEvolved-v1.1.8-api36.apk, sha256 ff01297a8afe688891b0c0b04e40774205305cdc6ae8f298d07b928e8630152d.
Upstream issue: https://github.com/MrxSiN/PixelPhotosEvolved/issues/14
