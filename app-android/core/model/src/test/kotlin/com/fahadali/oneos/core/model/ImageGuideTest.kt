package com.fahadali.oneos.core.model

import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

class ImageGuideTest {
    /**
     * The checkout root, so the guide is found from any working directory. It used to be
     * `../../../docs/download-images.md`, which only resolves when Gradle runs the test from
     * `core/model` - a green that described how the test was launched rather than what it checked.
     */
    private val repoRoot: File by lazy {
        System.getProperty("oneos.repoRoot")?.let { File(it) }
            ?: generateSequence(File("").absoluteFile) { it.parentFile }
                .firstOrNull { File(it, "docs/download-images.md").isFile }
            ?: File("").absoluteFile
    }

    /** docs/download-images.md is the generated guide; on a change, the new text is written next to the build. */
    @Test
    fun checkedInGuideMatchesThePhoneList() {
        val doc = File(repoRoot, "docs/download-images.md")
        val now = ImageGuide.markdown(profiles = Profiles.RELEASE)
        if (!doc.isFile || doc.readText() != now) {
            File("build/download-images.md").apply { parentFile.mkdirs() }.writeText(now)
        }
        assertEquals("docs/download-images.md is out of date: copy core/model/build/download-images.md over it", now, doc.takeIf { it.isFile }?.readText())
    }
}
