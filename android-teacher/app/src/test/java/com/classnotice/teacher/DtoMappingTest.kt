package com.classnotice.teacher

import com.classnotice.teacher.data.network.ClassNoticeJson
import com.classnotice.teacher.data.network.DeviceDto
import com.classnotice.teacher.data.network.ErrorResponseDto
import com.classnotice.teacher.data.network.LoginRequestDto
import com.classnotice.teacher.data.network.LoginResponseDto
import com.classnotice.teacher.data.network.NotificationCreateRequestDto
import com.classnotice.teacher.data.network.parseHttpError
import com.classnotice.teacher.domain.model.roleLabel
import com.classnotice.teacher.domain.model.toDomain
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response

class DtoMappingTest {
    @Test
    fun loginResponseMapsUserRolesAndScopes() {
        val payload = """
            {
              "user": {
                "id": 7,
                "username": "teacher-1",
                "display_name": "测试教师",
                "status": "active",
                "must_change_password": false,
                "roles": [
                  {
                    "role_code": "subject_teacher",
                    "scopes": [
                      {"scope_type": "class", "class_id": 3}
                    ]
                  }
                ]
              },
              "session": {
                "id": 12,
                "client_type": "desktop_teacher",
                "created_at": "2026-12-05T12:00:00",
                "current": true
              },
              "access_token": "opaque-token"
            }
        """.trimIndent()

        val response = ClassNoticeJson.decodeFromString<LoginResponseDto>(payload)
        val user = response.user.toDomain()

        assertEquals("opaque-token", response.accessToken)
        assertEquals("测试教师", user.displayName)
        assertFalse(user.mustChangePassword)
        assertEquals("subject_teacher", user.roles.single().roleCode)
        assertEquals(3L, user.roles.single().scopes.single().classId)
        assertEquals("任课教师", roleLabel(user.roles.single().roleCode))
    }

    @Test
    fun loginRequestAlwaysIncludesDesktopClientType() {
        val request = LoginRequestDto(username = "teacher", password = "secret")
        val json = ClassNoticeJson.encodeToString(LoginRequestDto.serializer(), request)
        assertTrue(json.contains("\"client_type\":\"desktop_teacher\""))
    }

    @Test
    fun errorEnvelopeIsParsedWithoutLeakingUnknownFields() {
        val body = """
            {"code":"FORBIDDEN","message":"无权访问该通知","request_id":"req-123","details":{}}
        """.trimIndent()
        val response = Response.error<Any>(
            403,
            body.toResponseBody("application/json".toMediaType()),
        )
        val error = parseHttpError(HttpException(response))

        assertEquals(403, error.statusCode)
        assertEquals("FORBIDDEN", error.code)
        assertEquals("无权访问该通知", error.message)
        assertEquals("req-123", error.requestId)
    }

    @Test
    fun invalidErrorBodyStillProducesStableFallback() {
        val response = Response.error<Any>(
            502,
            "proxy failure".toResponseBody("text/plain".toMediaType()),
        )
        val error = parseHttpError(HttpException(response))

        assertEquals(502, error.statusCode)
        assertEquals("HTTP_502", error.code)
        assertTrue(error.message.contains("502"))
    }

    @Test
    fun errorEnvelopeCanBeDecodedIndependently() {
        val parsed = ClassNoticeJson.decodeFromString<ErrorResponseDto>(
            """{"code":"UNAUTHORIZED","message":"登录状态已失效"}""",
        )
        assertEquals("UNAUTHORIZED", parsed.code)
    }

    @Test
    fun devicePayloadCarriesOnlineState() {
        val device = ClassNoticeJson.decodeFromString<DeviceDto>(
            """
                {
                  "id": 9,
                  "public_id": "device-uuid",
                  "class_id": 3,
                  "status": "active",
                  "is_online": true,
                  "last_seen_at": "2026-12-07T10:00:00",
                  "created_at": "2026-12-06T10:00:00"
                }
            """.trimIndent(),
        ).toDomain()
        assertTrue(device.isOnline)
        assertEquals(3L, device.classId)
    }

    @Test
    fun notificationCreateRequestUsesServerFieldNames() {
        val json = ClassNoticeJson.encodeToString(
            NotificationCreateRequestDto.serializer(),
            NotificationCreateRequestDto(
                classId = 3,
                title = "作业提醒",
                body = "请完成练习",
                category = "homework",
                priority = "important",
            ),
        )
        assertTrue(json.contains("\"class_id\":3"))
        assertTrue(json.contains("\"category\":\"homework\""))
        assertTrue(json.contains("\"priority\":\"important\""))
    }
}
