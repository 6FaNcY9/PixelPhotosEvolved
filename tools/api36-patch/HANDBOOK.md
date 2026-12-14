# Pixel Photos Evolved (PPE) — maintainer handbook

Scope: PPE 1.1.8 (versionCode 46, `io.github.mrxsin.pixelphotosevolved`), Google Photos 7.97,
upstream https://github.com/MrxSiN/PixelPhotosEvolved. Written 2026-12-14 from the public repo
(`~/projects/PixelPhotosEvolved`) and a jadx decompile of the released APK on the laptop
(`ssh pc`, `~/Projects/android-lab/ppe-patch/jo/sources/`).

Legend: **[V]** read in the decompiled code or repo file; **[I]** inferred (not run, not traced on a
device). Line numbers are for `jo/sources/xax/P0d2d1ef5389a9888.java` (jadx output of the
*unpatched* classes2.dex). jadx output is lossy for XAX code; check anything critical in smali
(`jo` was made with jadx; use `baksmali`/`apktool` on `work/classes2.dex` for byte truth).

---

## 1. What ships, and how the code looks

APK contents [V]:

| Entry | What |
|---|---|
| `classes.dex` (728 B) | `ppe.Module` — libxposed `XposedModule`; `onPackageReady → P0d2d1ef5389a9888.entry(this, param)` |
| `classes2.dex` (~709 KB) | `xax.P0d2d1ef5389a9888` (all logic, ~1600 static methods `fN`) + `ppe.State` (volatile static fields) |
| `classes3.dex` (~2.9 MB) | DexKit 2.3.0 Java side, flatbuffers, kotlin stdlib |
| `lib/arm64-v8a/libdexkit.so` | DexKit JNI; loaded with `System.load(nativePath.replace("libppepolicy.so","libdexkit.so"))` (12430, 13383) |
| `lib/arm64-v8a/libppepolicy.so` | static ARM64 ELF executable (not JNI): the policy oracle, run as a child process |
| `META-INF/xposed/java_init.list` | `ppe.Module`; `module.prop` minApiVersion=targetApiVersion=102, staticScope=true; `scope.list` = `com.google.android.apps.photos` |
| `META-INF/ppe/licenses` | third-party notices |

Code shape (XAX compiler output) [V]:
- One class `P0d2d1ef5389a9888` implements every functional interface the code needs. An instance
  `new P0d2d1ef5389a9888(k)` is a closure; `intercept/apply/get/run/handle/onClick/...` switch on
  `this.k` and call one `fN` (unknown k → `throw new Error("XAX trap")`). A map of `k → fN` per
  interface method is the first thing to build when reading it (our helper: `disp.txt`, see §9).
  Key dispatch for hooks: `intercept` (line ~23673) k16→f56, 47→f216, 53→f245, 77→f364, 90→f420,
  97→f453, 100→f468, 102→f493, 156→f738, 176→f864, 203→f960, 211→f1010, 226→f1074, 232→f1102,
  257→f1237, 315→f1485, 332→f1555.
- `new Object[1][0]` and `f1316()` are `null`.
- `CompletableFuture.completedFuture(x).thenApply(P(a)).exceptionally(P(b)).join()` = `try { a(x) } catch { b(e) }`.
  `supplyAsync(P(k))` = run `get()` of k on the common pool.
- Short `fN()` returning `f943("ppe_<hash>", "English")` are localized UI strings; short
  `fN()` returning `f110("<key>", null)` are symbol-table lookups (174 such getters, e.g.
  f329=`ccdb`, f1222=`#ccdb.m0`, f610=`baxa`, f1515=`#gen`, f1385=`#snap`, f461=`#uxk.m0`).
- Branch-free bit tricks replace `if`: `x ^ 37` then `((v|-v)>>>31)^1` = `(SDK_INT == 37)`.

Source availability: the repo has docs, reports, the policy Brainfuck/ABI and release workflows,
but **not** the XAX/BBC sources or build scripts (`build/` is git-ignored; `docs/REPRODUCE.md`
names private scripts `port798.py, ui13x.py, release.py, build.py, derive.py, dexparse.py,
rules2str.py, callcheck.py, i18nscan.py`). Every code fact below is from the decompile.

---

## 2. Startup flow

Entry `entry(module, param)` (~line 240) [V]:
1. `State.api = module`; `State.nativePath = moduleAppInfo.nativeLibraryDir + "/libppepolicy.so"` (245).
2. Hooks `TextView.onAttachedToWindow` → id `ppe.profile.attach.v2` (k211/f1010; injects the
   PPE entry on the Photos profile page) (244).
3. Hooks the Photos `Application` subclass `onCreate` (class from `ApplicationInfo.className`,
   fallback `android.app.Application`; f490/f741) → id `ppe.backup.lifecycle.v1`, k232/f1102 (247).
4. Hooks `SystemProperties.get(String)` and `get(String,String)` → `ppe.identity.sysprop.v1/.v2`,
   k53/f245 (250-251). **Installed unconditionally** on every Photos start; f245 only spoofs
   while `State.identityApplied` is true.

All hooks use `ExceptionMode.PROTECTIVE` [V].

`Application.onCreate` interceptor f1102 (1657) [V]:
1. **f883 → k146/f674 Safe Mode check**: prefs `pixel_photos_evolved`; if `safe_mode_loop` is
   set → remove `safe_mode_loop/first/count`, and if `enabled` → `enabled=false`,
   `safe_mode_disabled=true`, log "Safe Mode: ...".
2. **f996 (23271)**: `chain.proceed()` (Photos' own onCreate runs first), then `f75()` gate,
   `f1164()`, then if gate==0 → `identityStatus = "Unsupported Photos / Android / ABI; native
   behavior retained"`; else:
   - f1017: k310/f1470 captures native manufacturer / build id / `nativeUploadProfile`;
     k193/f921 installs the Video Boost router (§3.3);
   - f412 identity (§3.1); f323 feature hooks (`ppe.identity.feature.v1/v2` on
     `ApplicationPackageManager.hasSystemFeature`, k176/f864, 11441);
   - f611 → async f937 backup-offer hooks (§3.2); f30 → async f417 boost state observer (§3.3).
3. **f349**: installs a default `UncaughtExceptionHandler` (k249/f1194 → f467 crash counter).
4. **f1287 → k80/f373**: if `safe_mode_disabled`, hooks `Activity.onResume`
   (`ppe.safemode.resume.v1`, k90/f420, 12318) to show the "Safe Mode is on" sheet.

### Gate functions (all hardcode SDK 37) [V]
| Fn | Line | Condition | Used by |
|---|---|---|---|
| f75 | 19292 | sets `State.nativeModel=f575()`, **calls f917() (full DexKit scan) first**, then SDK==37 & 64-bit & ABI[0]=arm64-v8a | f996 only |
| f196 | 9433 | SDK==37 & 64-bit & arm64 (+ symbol check) | f1164 (2407), f382 (12501) |
| f1079 | 1364 | `nativeModel=f575()`, `f1529()` (18 Library-Manager class keys present) & SDK==37 & 64-bit & arm64 | 12 call sites (f1103, f1233, f1324, f1508, f235, f497, f5, f518, f894, f956, f98, f995) — Library Manager / reclaim UI gating |
| f844 | 20537 | `State.backupBoundary` & SDK==37 & 64-bit & arm64 | f1466, f1502, f181 (9144), f533 |

The API-36 patch (§8) rewrites the `const/16 0x25` next to each `sget SDK_INT` in these four.

### Symbol resolution (f917, 21496) [V]
- Cache: prefs `ppe_symbols`, keys `sig`, `table`, `fails`, `failsig`.
  `sig = "<Photos longVersionCode>/<lastUpdateTime>/rules-4cc7eb7c9541"`; `table = "k=v;k=v;..."`.
- Hit (sig equal) → log "Symbols: cache". Miss → k95/f446 DexKit scan.
- `null` result → f550 (15659): bump `fails`; after 3 failures for the same sig, write an empty
  table with the sig ("DexKit scan failed (n of 3)") → no more scans until sig changes.
- Success → write `table`+`sig`, log "Discovery times (us): ..." (from `State.dkTimes`) and
  "Symbols: <src>, N entries, T ms; missing [...]" against the required key list (21536).
- Getter `f110(key, default)` (1644) = `f917().get(key)`.

Per-feature presence checks [V]: f281 (10991) = `baxa, baxf, baxs, baxu` (backup offer);
f1529 (7922) = 18 keys `aahm ajzn amud calu caly calz cawc cdmo cnxj noz pgo pht tpx tqv yvp ywm yxd yxq`
(Library Manager / reclaim); f1410 (6076) = router reflective prep f614 (16674) succeeds.

---

## 3. Feature map

Reachable symbol keys per hook were computed with a call-graph walk (depth 4, `graph.py`, §9) [V for
listed edges; dynamic dispatch through stored closures may hide more].

### 3.1 Identity: Unlimited Original Quality (Pixel XL) / Unlimited Storage Saver
- **f7 (18185)** builds `State.sysProps`: `ro.product.{brand,manufacturer,device,name,model,marketname}`
  (and vendor/system/odm/system_ext/product variants), fingerprints of `vendor/system/bootimage/
  odm/system_ext/product`, `ro.build.{id,type,tags,incremental,security_patch}`, `ro.hardware`,
  `ro.board.platform` from the profile table via **f45(i)** (13596; f392 = profile index from
  settings, f1437 = table). Pixel XL reference: `marlin`, `QP1A.191005.007.A3`, `5972272`,
  `2019-12-05`. `State.pixelFeatures` = {f45(9), f45(10), `PIXEL_EXPERIENCE`, `PIXEL_PRELOAD`, f45(11)}.
- **f412 (12873)**: if `enabled` (default true) and (`pixel_xl_backup` default true or
  `storage_saver_backup` default false) → writes `android.os.Build.BRAND/MANUFACTURER/DEVICE/
  PRODUCT/MODEL/FINGERPRINT/BOARD/HARDWARE/ID/TYPE/TAGS` and `Build.VERSION.INCREMENTAL…` via
  `jdk.internal.misc.Unsafe.putObject` on the static fields; sets `identityApplied`; else
  `identityStatus = "Reported device: this phone"`. Storage Saver picks the model from
  `storage_saver_model` [V key; mapping I].
- **f245** (sysprop hook) / **f864** (hasSystemFeature hook) return the spoof only when
  `identityApplied`.
- Symbol keys: none directly; identity is device-level.

### 3.2 Backup offer (which plan Photos offers) — `ppe.backup.generation.v1` / `ppe.backup.snapshot.v1`
- **f937 (21850)**, async: needs f281; loads enum class `baxa` (f610), checks field `#baxa.f0`
  (f220) is the expected constant name (f45(6..8), via f391 = `Enum.valueOf` + static field
  name match); hooks the method `#baxf.m0` on `baxf` returning that enum (k77/f364 →
  `ppe.backup.generation.v1`, 21879) and the `baxs(String, baxa, boolean)` constructor
  (k100/f468 → `ppe.backup.snapshot.v1`, 21880); sets `State.backupBoundary=true` (21881),
  `State.pixel2016`; f181 deoptimizes the callers listed in `#gen` (`|cls.m|` list) and `#snap`
  (f1556 → f1311: `api.deoptimize` every method with that name, 4774; log "Backup hook callers
  deoptimized"/"Hook caller not deoptimized"). Failure → f656 (17374): `backupBoundary=false`,
  "Backup hooks unavailable; native behavior retained".
- Keys: `baxa baxf baxs (baxu) #baxa.f0 #baxf.m0 #gen #snap`.
- Policy oracle decides the offer: input `{1,1,0,0,1,b,0,0,0,0,0}` (18248), `{1,5,0,0,0,b,bF290,0,1,0,0}` (7741).

### 3.3 Video Boost
**State observer** (read-only):
- Gate-on path: **f417 (13026)**, k102/f493 → `ppe.boost.state.v1` on `#uxk.m0` (param type `caly`,
  return `uxi`, public non-static); sets `boostHookInstalled=true` (13041); "Native Video Boost
  state observer installed; requests unchanged" or "...signature mismatch; passive fallback".
- Gate-off path: **f1164 → f343 → f382 (12430-12515)** opens a *second* DexKit bridge, finds a
  resolver with 5 states (`State.dexkitStates`), and **if f196()==0** hooks it as
  `ppe.boost.state.dexkit.v1` (k257/f1237), sets `boostHookInstalled=true` (12503).
- Keys: `uxc uxe uxf uxg uxh uxi uxk caly #uxk.m0`.

**Upload router** — `ppe.boost.router.0..5.v1` (f921, 21669-21704):
- Requires `State.nativeUploadProfile` (f1470) and f1410 (f614 reflective prep: fills
  `State.vbHdr/vbReq/vbBld/vbDev("BLANFORD")/vbCtx/vbList` field names via f957/f127).
- Six methods: `ccdb.#ccdb.m0`, `cdbs.#cdbs.m0` (returns Map), `ccdb.#ccdb.m1`, `ccad.#ccad.m0`,
  `bnwx.#bnwx.m0` (returns `cqfs`), `ccdb.#ccdb.m2` (returns `ccbx`); checks void/non-static;
  interceptors k47/f216, k203/f960, k332/f1555, k97/f453, k16/f56, k226/f1074. Per-request state
  in weak synchronized maps `State.routeHeaders/Jobs/Facts/Requests`. Log "Scoped Video Boost
  router installed..." / "...unsupported; pass-through". Sets `routerInstalled` (21704).
- Keys reachable: `bnwx ccad ccai ccbu ccbx cccj cccq cccx ccdb cdbs coti cqfs #bnwx.m0 #ccad.m0
  #ccdb.m0-2 #cdbs.m0 #build #cow #vb.orig #vb.pair #vb.req`.
- Policy: `{1,3,2,2,1,1,1,1,1,0,0}` must give out0=2 (581 `^2`), 22030 checks several vectors.
- Repo docs: `VIDEO_BOOST.md`, `VIDEO_BOOST_RECLAIM.md`.

### 3.4 Video Boost Storage Reclaim
- `ppe.reclaim.actor.v1` (k315/f1485, hook at ~13632). Actor class found by string rule
  `T`actor.v`Account store GAIA ID does not match backend GAIA ID` (f834, 20215) plus
  `#trash.remote`, `#trash.all`, `trashwrap` (`K`...MoveToTrashActionWrapper`).
- Journal prefs `ppe_reclaim_journal_v1`, stages 0,1,2,4,5,6,7; recovery files in
  `files/ppe_reclaim_recovery/` (repo `RECLAIM_HANDOFF.md`) [V doc, code paths I].
- Gated by f1079/f844 (SDK 37 + backupBoundary / f1529 keys).

### 3.5 Library Manager (Smart Filter, album tools)
- Opens Photos' local `gphotos<N>.db` read-only on a background thread (repo
  `docs/LIBRARY_TOOLS.md`, 1.2.0-dev doc) [V doc].
- `ppe.library.viewer.v1` on `Activity.startActivityForResult` (k156/f738, 11053) to open items.
- Album keys: `alb_params` (`T`...AddToCollectionParams{accountId=`), `alb_mc`
  (`M`alb_mc`alb_params`m`-`=alb_params^int^java.util.Collection^?^~boolean`), `#alb.dest/.dk/
  .load/.localid/.params/.query/.rkf/.run/.task`, `#PhotoDownloadTask.m0`, `dlreq`, `bgtask`, `bgmgr`.
- Prefs: `lt_limit`, `lt_alb_sort`, `lt_alb_grid`, `history`, `excluded`, `dedup`, `format`.
- UI gated by f1079 (f1529's 18 keys + SDK 37).

### 3.6 Maps
f838 (20350): `K`map.view`com.google.android.gms.maps.MapView`, `#map.create`, `#map.async`
(log "Maps: create ..."). Used by the library/location UI [I].

### 3.7 Profile entry, settings UI, diagnostics
- f1010 (TextView attach) adds the PPE row on the profile page; settings pages are built in code.
- Diagnostics page (~11520-11590) [V]:
  - "Unlimited Original Quality" = `backupBoundary & (!pixel_xl_backup | backupVerified)`
  - "Unlimited Storage Saver" = `backupBoundary & (!storage_saver_backup | backupVerified)`
  - "Video Boost status" = `boostHookInstalled`
  - "Video Boost uploads" = `routerInstalled`
  - "Diagnostic logging" toggle = pref `verbose`.
  - Shows version string literal `"1.1.8"` (11527), Android release+SDK, `nativeModel`, Photos
    versionName, libxposed API, framework name/version.

---

## 4. DexKit rules

### 4.1 Where they live
- Phase 1 **f446 (13381)**: `BatchFindClassUsingStrings`, one group per class key
  (`aahm abin abiy abza acaz acnx ajzn alsa amud baxa baxs behj bnes bney cawc cbte cbug cbuy
  cbzj ccad ccai ccbt cccj cccp cccx ccdb ccxa cdbs cdmo cgpw coti cqfs cxmy cygl noz pgo pht tmi
  tqv trc tvo uxc uxe uxg uxh wae wgj yvn yvp yxq`), strings split on `^` (f1284), unique hit only
  (`list.size()==1`). Then ~30 single rules (13446-13562), then k13/f46 phase 2.
- Phase 2 **f46 (13740)**: `#cow/#build` (coti protobuf, invokes isMutable/isInitialized), `#gen`
  (callers of `bawz` method returning `baxa`, restricted to {baxu, abzm, abza, wae, wgj, tmi}),
  `#snap` (baxu methods invoking the baxs ctor); f513 (14561) `#cxz/#cxa` on `ccxa`;
  **f689 (18037)** loop over 92 member rules ("Members: N of 92 resolved; missing [...]");
  f838 maps; f834 actor/trash.
- Interpreter **f1141** (times each rule into `State.dkTimes` as `key=us;`) → **f389 (12608)**.
- Rule-set hash in the cache sig: `rules-4cc7eb7c9541`. Repo mirror of the rules (older
  generation): `report/dexkit-rules-1.4.1.json`, `report/dexkit-1.4.1.md`.

### 4.2 Encoding (backtick-separated; `^` separates type lists; first sig element = return/field type)
| Kind | Form | Meaning (handler) |
|---|---|---|
| `M` | ``M`key`from`m|f`name|-`sig`` | member of class `from`; returns the unique captured `?` type not already in the map (f1507/f80) |
| `S` | ``S`key`from`` | superclass (f1404) |
| `I` | ``I`key`from`` | sole obfuscated interface (f324) |
| `D` | ``D`key`ctor`abstract`static`sig`` | app-wide method declaration match (flags `1`/`0`), unique declaring class (f158) |
| `C` | ``C`key`cls`sig`callerSig`` | unique method of cls with sig, then unique caller class (f163) |
| `N` | ``N`key`=ret`k`` | class with exactly k abstract no-arg methods returning ret (f1109) |
| `U` | ``U`key`base`string`` | subclass/implementor of base using string (f198) |
| `X` | ``X`#key`cls|@kept.Class`m|f`i|s`sig`preds`` | member name (f657) |
| `T` | ``T`key`str1^str2...`` | class using all strings (f776) |
| `K` | ``K`key`literal.Class`` | kept (non-obfuscated) class (f1558) |

Type tokens (f369/f408): `*` any obfuscated name (f709: no `.`, no `[`, not primitive); `?`
capture (all `?` in a rule must be the same obfuscated type); `=key` resolved symbol; literal
FQCN; trailing `~type` = optional last parameter.

X predicates (`+` = AND, `!` = NOT). Field (f1567): `W:@cls` written by class, `r:@cls` read by
class, `K:str` read-then-write chain near string (f751), `o` read outside own class, `-` true,
`e:CONST` enum constant name (f391). Method (f730): `-`/`impl` true, `s:str` uses string,
`i:clsKey.methodKey` invokes, `c` called from rule's class, `C:@cls` caller class, `v` invokes a
void no-arg method of the same class, `x:sig` invokes method with sig; `impl` → class = unique
implementor (f531).

Examples [V]: ``X`#trc.f0`trc`f`s`=trc`e:CANCELLED_BY_USER``;
``X`#cccp.m0`cccp`m`i`void^android.net.Uri`C:@com.google.android.apps.photos.upload.intent.UploadMediaToAccountTask``;
``D`tnk`0`1`0`void^int^long^=trc^boolean``; ``N`tpx`=tqv`2``.

### 4.3 Adding / fixing a rule (needs upstream sources)
1. Prefer anchors that survive R8: strings, kept framework/`com.google.android.apps.photos.*`
   names that are not obfuscated, enum constant names, signatures built from `=key` refs.
2. Add the key to the required list (21536) and to the feature's presence check (f281/f1529).
3. Changing rules changes the rule hash → caches re-scan once on every device.
4. Verify uniqueness on at least the current and previous Photos version (DexKit `findClass`
   with the same matcher); log the per-rule time from "Discovery times (us)".

---

## 5. Native policy (`libppepolicy.so`)

ABI (repo `policy/ABI.md`) [V doc + code]:
- stdin: exactly 11 bytes `[v, op, mc, ws, cap, m, x, s, b, xb, e]`; exit 0; stdout exactly 2 bytes
  within 2 s. `out0`: 0 pass, 1 Pixel XL, 2 native, 3 modern, 4 local offer; `out1`: editing.
- Caller **f1278 (4211)**: `new ProcessBuilder(State.nativePath).start()`, write 11 bytes,
  `waitFor(2 s)` else `destroyForcibly`, exit must be 0, read up to 3 bytes, must be exactly 2,
  `out0 ≤ 4`, `out1 ≤ 2`; returns `out0 + 256*out1` or -1.
- Memo **f806 (20002)**: `State.policyMemo` keyed by `new String(bytes, 0)`; only results ≥0 are
  cached.
- Call sites: 581, 7741, 18248, 22030.
- Source: Brainfuck in the repo (3,279 of 3,840 commands, 25,814 bytes) compiled by BBC.

---

## 6. Settings, prefs, logging

Prefs file `pixel_photos_evolved` (f1328) [V keys by grep]:
`enabled` (true), `pixel_xl_backup` (true), `storage_saver_backup` (false), `storage_saver_model`,
`detect_video_boost` (true; read but result unused at 11555), `verbose` (false), `safe_mode_loop`,
`safe_mode_first`, `safe_mode_count`, `safe_mode_disabled`, `safe_mode_reports`,
`charge_before`, `lt_limit`, `lt_alb_sort`, `lt_alb_grid`, plus library/export keys (`history`,
`excluded`, `dedup`, `format`, `queue`, `account`, ...).
Other prefs: `ppe_symbols` (§2), `ppe_reclaim_journal_v1`, and Photos' own `accounts` (read).

Safe Mode counter **f467 (13932)**: crash within 60 s of `safe_mode_first` increments
`safe_mode_count`; at 3 sets `safe_mode_loop` (next start disables PPE). Then classifies the
stack (`at xax.P` / `at ppe.` → PPE-caused).

Logging: tag `PixelPhotosEvolved`, 69 `Log.i/w/e` sites; extra detail only with `verbose`.
Status strings: `State.identityStatus`, `dexkitStatus`, `routerStatus`, `backupStatus`.
Useful grep: `logcat -s PixelPhotosEvolved` (look for "Symbols:", "Members:", "Discovery times",
"router", "observer", "Safe Mode").

---

## 7. Release and signing pipeline [V repo]

- The APK is built off-CI with private XAX/BBC tooling (see §1). `docs/REPRODUCE.md`: aapt2 36.0.0
  against android-37.0, minSdk 33 / target 37, `zipalign -P 16 -f 4`, v2 signing;
  `toolchain.lock.json`: XAX `b9108b7` (release 0052), BBC `b1c7e0f`, DexKit 2.3.0, D8 37.0.0.
- `module/pixel_photos_module-signed.apk` is committed, signed with the XAX public test key.
- `.github/workflows/release.yml` on tag `v*`: `aapt dump badging` versionName must equal the tag,
  re-sign with `apksigner` using secrets `SIGNING_KEY/ALIAS/STORE_PASSWORD/KEY_PASSWORD`,
  publish a GitHub release with body `RELEASE_NOTES.md`.
- `.github/workflows/xposed-sync.yml` mirrors to `Xposed-Modules-Repo/<pkg>` with tag
  `<versionCode>-<versionName>`.

---

## 8. Patching the compiled APK (what we did for API 36)

Files: `~/projects/ppe-api36/{patch_gate.py, repack.py, README.md}`; laptop work dir
`~/Projects/android-lab/ppe-patch/` (`in/PixelPhotosEvolved-v1.1.8.apk`, `work/classes2.dex`,
`classes2.patched.dex`, `unsigned.apk`, `PixelPhotosEvolved-v1.1.8-api36.apk`, `jadx/`, `jo/`,
`jp/`; signing key in `key/` — do not print its password).

Steps:
1. Extract `classes2.dex`.
2. `python3 -I patch_gate.py classes2.dex classes2.patched.dex 37 36 4` — finds the field index of
   `Build$VERSION.SDK_INT`, scans every `sget` (0x60) of it, and within 0x80 bytes after it a
   `const/16` (0x13) with literal 37; asserts exactly 4 hits (f75, f196, f1079, f844), rewrites
   to 36, fixes the DEX SHA-1 signature and Adler32 checksum.
3. `repack.py`: rebuild the zip with stored entries, fixed 1980 timestamps, 4-byte alignment
   (4096 for `.so`), drop v1 `META-INF/MANIFEST.MF/*.SF/*.RSA`.
4. `apksigner sign` with our key (v2/v3), `apksigner verify`.
5. Verify: decompile into `jp/` and diff against `jo/`: only the four literals differ.

Limits:
- Signed with a different key → must uninstall upstream first; upstream and Xposed-repo updates
  will not install over it. Module prefs are in Photos' data (`pixel_photos_evolved`), so they
  survive a module reinstall [I].
- Only the gate literal changes: rules, identity tables, policy and Photos-version assumptions
  are unchanged. Whether Photos 7.97 behaves the same on Android 16 is **unverified**.
- Equality gate means a patched 36 build stops working on 37. A proper fix is `>= 36` (or a
  range) in source; byte-patching a range check needs an instruction change (not just a literal).
- jadx line numbers come from the unpatched DEX; the patched DEX has the same layout.

---

## 9. Bugs, fragile spots, risks (evidence)

1. **Gate = only SDK 37** in f75 (19297), f196 (9433), f1079 (1370), f844 (20542) [V]. Issue #14.
2. **Diagnostics says "Compatible" while the gate blocks** [V]: on SDK≠37, f1164 → f382 installs
   the read-only DexKit observer when `f196()==0` and sets `boostHookInstalled=true` (12501-12503);
   the "Video Boost status" row shows `boostHookInstalled` (11573). Identity rows use
   `backupBoundary`, which stays false there. Root cause of the issue #14 diag report.
3. **f75 runs the full DexKit scan before checking the gate** (f917 call before the SDK test,
   19292-19300) [V]: scan cost synchronously inside Photos' `Application.onCreate` even on
   unsupported Android/ABI. First start after a Photos update is slow.
4. **Second DexKit bridge on the unsupported path** (f382, `System.load` at 12430) [V]: extra
   startup cost and a hook installed although the gate said no.
5. **Partial symbol tables are cached as success** [V]: f46 calls
   `getClassData(map.get("coti"/"bawz"/"baxu"))` without null checks (13744, 13769, 13795). One
   missing phase-1 class throws, `exceptionally` (k221/f1050 "DexKit: ...") ends phase 2 (92
   member rules, #gen/#snap, maps, actor) but f446 returns the partial map and f917 stores it with
   the sig (21528). The 3-strike counter (f550) only counts total failure. Result: features stay
   off until Photos updates or the rule hash changes; clearing `ppe_symbols` is the only reset.
6. **Cache sig does not include the PPE version** (21504) [V]: release note 1.1.6 says retries
   stop "until Photos or PPE is updated" — only true if the rule hash changes.
7. **Hardcoded obfuscated member names in rules** (contradicts the repo's own AGENTS.md rule) [V]:
   ``M`abzm`acaz`m`p`?``, ``M`calu`bnes`m`f`?``, ``M`cnct`cccp`f`r`?``, ``M`cnew`cnfl`f`e`?``,
   ``M`cnes`cnew`f`A`?`` (f446, ~13450-13514). These break on the next R8 reshuffle.
8. **Sysprop hooks installed for every start** (250-251) [V], guarded only by `identityApplied`.
   Low cost, but it is a hook on a hot framework method in an unsupported setup.
9. **Enum initialization during scan** (f391 uses `Enum.valueOf`) [V]: runs Photos static
   initializers from the scan thread; side effects are unknown [I].
10. **Identity via `Unsafe.putObject` on `Build` statics** (f412) [V]: depends on
    `jdk.internal.misc.Unsafe` reflection; fragile across ART releases [I].
11. **Safe Mode counts any crash**, not only PPE crashes (f467: count/commit at 13940-13951
    before the stack classification at 13955) [V]. Three unrelated Photos crashes in 60 s disable
    PPE (`enabled=false`). Mild, but surprising.
12. **Policy failures are not memoized** (f806 caches only ≥0) [V]: if the binary cannot exec
    (noexec lib dir, SELinux, wrong ABI) every call spawns a process and may wait up to 2 s; call
    sites in UI paths would stall [I on thread]. Stderr is never drained (fine for 2-byte output).
13. **f513 (14597)** `str2` (`cccq`) may be null → NPE inside a protected block [V, low].
14. **Hardcoded `"1.1.8"` in diagnostics** (11527) [V]: easy to forget on release.
15. `detect_video_boost` is read and ignored on the diagnostics page (11555) [V]; whether other
    paths honour it was not traced [I].

---

## 10. Helping upstream (within AGENTS.md: no hardcoded obfuscated names; XAX/Brainfuck only)

The repo's contributor rules: rules must not name obfuscated members; logic changes go into the
XAX source and the policy into Brainfuck. Useful contributions that fit:
- **Issue/PR text, not code**: precise reports with line refs from §9 (items 2, 3, 5, 6, 7) and
  logcat lines ("Symbols:", "Members: N of 92", "Discovery times").
- **Gate**: propose `SDK_INT >= 36 && <= 37` (or a tested-set check) in XAX for f75/f196/f1079/
  f844, and make diagnostics use the same gate result (fix #2) — report Android 16 test results
  per feature (identity, offer hooks, router, reclaim, library) instead of a blanket "works".
- **Cache robustness**: include PPE versionCode in the sig; treat "missing required keys" as a
  failure for the 3-strike counter; null-guard phase-2 inputs so one missing class only disables
  its feature.
- **Rules**: replacement anchors for the five named-member rules (strings, `=key` signatures,
  `X` predicates like `W:@kept.Class`, `e:CONST`), validated on 7.97 and one older Photos build.
- **Startup**: move the gate before f917 and skip the DexKit observer when unsupported.
- **Safe Mode**: count only crashes whose stack contains `at xax.P` / `at ppe.`.
- Our byte patch is **not** an upstream contribution (different key, literal only); offer it as
  test evidence only.

---

## 11. Our helper scripts (local, not part of PPE)
In `~/.cache/claude-tmp/ppe/` (phone): `show.py` (print method bodies on the laptop:
`ssh pc 'MAX=n python3 - fNNN' < show.py`), `disp.txt` (k→fN dispatch map), `keys.py`/`idx.json`
(symbol-getter and UI-string index), `graph.py` (keys reachable from a function). They are
throw-away research tools; the canonical patch tools are `patch_gate.py` and `repack.py`.

## 12. Not done / open
- No device run: all runtime behaviour on Android 16 is unverified.
- Not read: `VIDEO_BOOST_RECLAIM.md`, `EVIDENCE.md`, `report/STATUS.md`; reclaim actor internals
  (f1485) and Library Manager query code were mapped only by keys and entry points.
- Smali check of item 2/4 (jadx may reorder the f196 condition in f382) still pending.
