package com.classnotice.teacher

import com.classnotice.teacher.data.local.DEFAULT_SERVER_URL
import com.classnotice.teacher.data.local.normalizeServerUrl
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ServerUrlTest {
    @Test
    fun packagedDefaultIsThePilotHttpsEndpoint() {
        assertEquals("https://class.qingyv.top:51443", DEFAULT_SERVER_URL)
    }

    @Test
    fun normalizesHttpsAndTrailingSlash() {
        assertEquals(
            "https://class.qingyv.top:51443",
            normalizeServerUrl(" https://class.qingyv.top:51443/ "),
        )
    }

    @Test
    fun keepsPathPrefixButRejectsQueryAndCredentials() {
        assertEquals(
            "https://example.test:8443/prefix",
            normalizeServerUrl("https://example.test:8443/prefix/"),
        )
        assertNull(normalizeServerUrl("https://example.test/api?x=1"))
        assertNull(normalizeServerUrl("https://user:pass@example.test/"))
        assertNull(normalizeServerUrl("ftp://example.test/"))
        assertNull(normalizeServerUrl("example.test"))
    }
}
