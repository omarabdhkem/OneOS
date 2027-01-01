# Building the app from a clean checkout

Two things stop a clean checkout from building. `app-android/README.md` covers
both, and one of its statements is the thing that stops a stranger: it names the
platform and the SDK levels (lines 450 and 540) and says at line 451 that "No
GitHub token is needed".

## 1. `compileSdk` 37.0 and the platform's package metadata

`app-android/app/build.gradle.kts` asks for `compileSdk { version = release(37) }` (line 526),
so the build needs the platform whose package id is `platforms;android-37.0`.

### It is in both repository index files

Fetched from `https://dl.google.com/android/repository/` on 2027-01-01:

- `repository2-3.xml`, line 591: `<remotePackage path="platforms;android-37.0">`
- `repository2-4.xml`, line 605: the same element.

Both files list 61 `platforms;android-*` paths, and the two lists are identical: `android-2`
through `android-37.2`, plus the 37.2 betas, `android-38.0-beta1`/`-beta2` and the canaries.
`build-tools;37.0.0` is in both. So a current `sdkmanager` installs the platform from either
index:

    sdkmanager --sdk_root="$ANDROID_HOME" "platforms;android-37.0"

Nothing in the tree pins build-tools: `grep -rn buildToolsVersion --include=*.kts` has no
match, so AGP chooses. An earlier cut of this note put `build-tools;37.0.0` in that command
as though the project required it; the package exists, the requirement does not.

JDK 21 is the toolchain: `jvmToolchain(libs.versions.jvmToolchain.get().toInt())` in all six
module build files, with `jvmToolchain = "21"` at `gradle/libs.versions.toml:5`.

### Installing the platform by hand

The index entry declares this shape, quoted from `repository2-4.xml`:

    <api-level>37.0</api-level>
    <extension-level>22</extension-level>
    <base-extension>true</base-extension>
    ...
    <uses-license ref="android-sdk-license"/>

and points at `platform-37.0_r02.zip`, 67281901 bytes, sha1
`ed8ebf7f8822a4de5686d427f237d2fa30ff7410` (the downloaded file matches that hash). The zip
carries no `package.xml`:

    $ unzip -l platform-37.0_r02.zip | grep package.xml
    (no match)

so a hand install has to write one. The zip's own `source.properties`
(`unzip -p platform-37.0_r02.zip android-37.0/source.properties`) says:

    Pkg.Desc=Android SDK Platform 17
    Platform.Version=17
    AndroidVersion.ApiLevel=37.0
    AndroidVersion.ExtensionLevel=22
    Platform.MinToolsRev=22

The first two disagree with the rest of the file. That is Google's own inconsistency, not a
transcription error here.

### What a hand-written `package.xml` has to say

Observed on 2027-01-01 in a hand-install attempt against AGP 9.4.1, recorded with its date
because it was not re-run for this cut: the SDK parser inside AGP reads the file with a
stricter schema than the index uses. Given the index's own shape, it printed

    Warning: SDK processing. package.xml parsing problem. Not a number: 37.0
    Warning: SDK processing. package.xml parsing problem. unexpected element (uri:"", local:"extension-level").
    Warning: SDK processing. package.xml parsing problem. unexpected element (uri:"", local:"base-extension").

With `<api-level>37</api-level>` as an integer, no `extension-level`/`base-extension`
elements, a `<license id="android-sdk-license" type="text">` element in the same file so the
`uses-license` ref resolves, and the directory named exactly as the declared `path`
(`platforms/android-37.0`), the platform registered and the build ran. A bare
`<uses-license ref="android-sdk-license"/>` with no license element produced `Undefined ID
"android-sdk-license"`, and a symlink from another directory name produced `Observed package
id ... in inconsistent location`. Any of these and the build stops with:

    Failed to find target with hash string 'android-37.0' in: <sdk>

An earlier version of this note said `platforms;android-37.0` was published only in
`repository2-4.xml` and that `repository2-3.xml` stopped at android-36. That was wrong: the
element is at line 591 of `repository2-3.xml` today, and both files carry the same 61 platform
paths. The mistake sent a reader looking for a tool upgrade they did not need, away from the
actual failure, which is why this section now quotes the line instead of asserting what a
file says.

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

### What the credential blocks, and what it does not

Naming a narrower Gradle target does not get around the credential by itself.
On 2027-01-01 the `test` task, run from `app-android`, put `:app:preFullDebugBuild`,
`:app:generateFullDebugBuildConfig` and `:app:generateFullDebugResources` in the task graph and
stopped with the same 401 on `tribalfs/oneui-design-0.9.13+oneui8.pom` - with no test run and
no test sources in `:app` at all.

The mechanism, so it does not have to be re-derived: AGP's `test` task for an application
variant depends on the main variant's BuildConfig and resource generation, so it resolves that
module's compile classpath before it looks for test sources. "No test sources" is true of the
test compile and false about the task graph.

Naming the modules that do have tests does avoid it, because none of them depends on the design
library - `:core:model`, `:core:safety` and `:core:root` declare junit and smali-dexlib2 only:

    ./gradlew :core:model:test :core:safety:test :core:root:test

That is what `.github/workflows/app-tests.yml` runs. `:app`'s own tests cannot run in CI until
the dependency question above is answered, and the workflow says so rather than pretending the
app is covered.
