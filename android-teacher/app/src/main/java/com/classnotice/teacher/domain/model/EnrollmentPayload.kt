package com.classnotice.teacher.domain.model

import java.net.URI
import java.net.URLDecoder
import java.nio.charset.StandardCharsets

data class EnrollmentPayload(
    val enrollmentId: String,
    val pairingCode: String,
)

sealed interface EnrollmentParseResult {
    data class Success(val payload: EnrollmentPayload) : EnrollmentParseResult
    data class Failure(val message: String) : EnrollmentParseResult
}

fun parseEnrollmentPayload(raw: String): EnrollmentParseResult {
    val value = raw.trim()
    if (value.isEmpty()) {
        return EnrollmentParseResult.Failure("请扫描或粘贴教室端配对二维码")
    }
    val uri = runCatching { URI(value) }.getOrNull()
    if (uri == null || uri.scheme != "class-notice" || uri.host != "enroll") {
        return EnrollmentParseResult.Failure("不是有效的教室端配对内容")
    }
    val params = parseQuery(uri.rawQuery)
    val enrollmentId = params["enrollment"].orEmpty()
    val code = params["code"].orEmpty()
    if (enrollmentId.isBlank() || code.isBlank()) {
        return EnrollmentParseResult.Failure("配对内容缺少 enrollment 或 code")
    }
    return EnrollmentParseResult.Success(EnrollmentPayload(enrollmentId, code))
}

private fun parseQuery(rawQuery: String?): Map<String, String> {
    if (rawQuery.isNullOrBlank()) {
        return emptyMap()
    }
    return rawQuery.split("&").mapNotNull { entry ->
        val index = entry.indexOf('=')
        if (index <= 0) {
            null
        } else {
            val key = decode(entry.substring(0, index))
            val value = decode(entry.substring(index + 1))
            key to value
        }
    }.toMap()
}

private fun decode(value: String): String =
    runCatching {
        URLDecoder.decode(value, StandardCharsets.UTF_8.name())
    }.getOrDefault(value)
