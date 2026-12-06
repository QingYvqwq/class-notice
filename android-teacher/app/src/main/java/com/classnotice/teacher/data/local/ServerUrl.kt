package com.classnotice.teacher.data.local

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

const val DEFAULT_SERVER_URL = "https://class.qingyv.top:51443"

fun normalizeServerUrl(value: String?): String? {
    val trimmed = value?.trim().orEmpty()
    if (trimmed.isEmpty()) {
        return null
    }
    val url = trimmed.toHttpUrlOrNull() ?: return null
    if (url.username.isNotEmpty() || url.password.isNotEmpty()) {
        return null
    }
    if (url.query != null || url.fragment != null) {
        return null
    }
    val defaultPort = if (url.scheme == "https") 443 else 80
    val path = url.encodedPath.trimEnd('/').takeUnless { it == "/" }.orEmpty()
    return buildString {
        append(url.scheme)
        append("://")
        append(url.host)
        if (url.port != defaultPort) {
            append(':')
            append(url.port)
        }
        append(path)
    }
}
