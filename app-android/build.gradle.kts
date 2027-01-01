import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

// One Kotlin for every module (docs/app/DESIGN.md section 10): declaring the
// Kotlin JVM plugin here puts KGP 2.4.21 on the shared build classpath, so
// AGP's built-in Kotlin compiles the Android modules with the same 2.4.21.
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.android.library) apply false
    alias(libs.plugins.kotlin.jvm) apply false
}

// A failing test prints its assertion, not only a stack frame. CI reported
// "AssertionError at StageScriptTest.kt:40" and nothing else, because Gradle
// prints frames by default: the message is what names the step that failed, and
// it was the one thing missing from the run.
subprojects {
    tasks.withType<Test>().configureEach {
        testLogging {
            events("failed")
            exceptionFormat = TestExceptionFormat.FULL
            showExceptions = true
            showCauses = true
            showStackTraces = true
        }
    }
}
