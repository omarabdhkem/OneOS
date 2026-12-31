# Building the app from a clean checkout

Two things stop a clean checkout from building. `app-android/README.md` covers
both, and one of its statements is the thing that stops a stranger: it names the
platform and the SDK levels (lines 450 and 540) and says at line 451 that "No
GitHub token is needed".

## 1. `compileSdk` 37.0 and the platform's package metadata

`app-android/app/build.gradle.kts` asks for `compileSdk { version = release(37) }`,
so the build needs `platforms;android-37.0` installed. Install it with the SDK
manager from current `cmdline-tools`:

    sdkmanager --sdk_root="$ANDROID_HOME" \
      "platforms;android-37.0" "build-tools;37.0.0"

Both packages are in Google's repository index: `repository2-3.xml` and
`repository2-4.xml` carry the same platform set, every platform from android-2
through android-37.2. Current `cmdline-tools` lists them, so this normally just
works. JDK 21 is required (AGP 9.4.1, Kotlin 2.4.21, `jvmToolchain(21)`).

If you install the platform by hand instead, by unzipping `platform-37.0_r02.zip`,
the `package.xml` you write has to declare `<api-level>37</api-level>` as an
integer. The shape Google's index uses for this package, `<api-level>37.0</api-level>`
with `<extension-level>22</extension-level>` and `<base-extension>true</base-extension>`,
is rejected by the SDK parser inside AGP 9.4.1:

    Warning: SDK processing. package.xml parsing problem. Not a number: 37.0
    Warning: SDK processing. package.xml parsing problem. unexpected element (uri:"", local:"extension-level").
    Warning: SDK processing. package.xml parsing problem. unexpected element (uri:"", local:"base-extension").

A `<uses-license ref="android-sdk-license"/>` with no inline `<license>` block
adds `Undefined ID "android-sdk-license"`, and the platform directory name has
to match the declared `path` exactly (`platforms/android-37.0`; a symlink from
another name gives `Observed package id ... in inconsistent location`). Any of
these and the build stops with:

    Failed to find target with hash string 'android-37.0' in: <sdk>

The zip's own `source.properties` also ships stale values (`Pkg.Desc=Android SDK
Platform 17`, `Platform.Version=17`) that do not match its
`AndroidVersion.ApiLevel=37.0`. They are harmless.

An earlier version of this note said `platforms;android-37.0` was published only
in `repository2-4.xml` and that `repository2-3.xml` stopped at android-36. That
was wrong: both files carry the package (`repository2-3.xml` at line 591) and
both list the same platform set. If you read that version, ignore it - an SDK
manager reading `repository2-3.xml` installs 37.0 fine, so the advice it gave
sent you looking for a tool upgrade you do not need, away from your actual
failure.

## 2. `oneui-design` comes from GitHub Packages, not Maven Central

`:app` depends on `io.github.tribalfs:oneui-design:0.9.13+oneui8`
(`app-android/gradle/libs.versions.toml`). `settings.gradle.kts` reads
credentials from `~/.config/twidget/github.properties` (`ghUsername`,
`ghAccessToken`) or `GH_PACKAGES_USER` / `GH_PACKAGES_TOKEN`, and notes that a
token should not be needed because the library is on Maven Central. The README
says it too, at line 451: "No GitHub token is needed." Both statements are
wrong for this dependency. At the time of writing the library is not on Maven
Central: `search.maven.org` returns no artifacts for group
`io.github.tribalfs`, and every JitPack build of `io.github.tribalfs/oneui-design`
reports `Error`. Without credentials, dependency resolution fails:

    Could not resolve io.github.tribalfs:oneui-design:0.9.13+oneui8.
      > Could not GET 'https://jitpack.io/io/github/tribalfs/oneui-design/0.9.13+oneui8/oneui-design-0.9.13+oneui8.pom'.
         > Received status code 400 from server: Bad Request
      > Could not GET 'https://maven.pkg.github.com/tribalfs/*/io/github/tribalfs/oneui-design/0.9.13+oneui8/oneui-design-0.9.13+oneui8.pom'.
         > Received status code 401 from server: Unauthorized

So the app builds only with a GitHub token that can read that package:

    mkdir -p ~/.config/twidget
    printf 'ghUsername=<github-user>\nghAccessToken=<token-with-read:packages>\n' \
      > ~/.config/twidget/github.properties

The repository URL in `settings.gradle.kts` contains a literal `*` in the
repository position (`maven.pkg.github.com/tribalfs/*`); GitHub Packages expects
`maven.pkg.github.com/<owner>/<repository>` - the library's own README uses
`maven.pkg.github.com/tribalfs/oneui-design` - so check that path once a token is
in place.

The probe build target is `:app:assembleProbeRelease`.
