package com.classnotice.teacher.data.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
data class LoginRequestDto(
    val username: String,
    val password: String,
    @SerialName("client_type") val clientType: String = "desktop_teacher",
)

@Serializable
data class LoginResponseDto(
    val user: UserDto,
    val session: SessionDto? = null,
    @SerialName("access_token") val accessToken: String? = null,
    @SerialName("csrf_token") val csrfToken: String? = null,
)

@Serializable
data class SessionDto(
    val id: Long,
    @SerialName("client_type") val clientType: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("last_seen_at") val lastSeenAt: String? = null,
    @SerialName("expires_at") val expiresAt: String? = null,
    val current: Boolean = false,
)

@Serializable
data class UserDto(
    val id: Long,
    val username: String,
    @SerialName("display_name") val displayName: String,
    val status: String,
    @SerialName("must_change_password") val mustChangePassword: Boolean,
    val roles: List<RoleAssignmentDto> = emptyList(),
)

@Serializable
data class RoleAssignmentDto(
    @SerialName("role_code") val roleCode: String,
    val scopes: List<ScopeDto> = emptyList(),
)

@Serializable
data class ScopeDto(
    @SerialName("scope_type") val scopeType: String,
    @SerialName("school_id") val schoolId: Long? = null,
    @SerialName("grade_id") val gradeId: Long? = null,
    @SerialName("class_id") val classId: Long? = null,
)

@Serializable
data class ClassDto(
    val id: Long,
    @SerialName("school_id") val schoolId: Long,
    @SerialName("grade_id") val gradeId: Long,
    @SerialName("homeroom_teacher_id") val homeroomTeacherId: Long? = null,
    val name: String,
    val status: String,
)

@Serializable
data class ClassPageDto(
    val items: List<ClassDto> = emptyList(),
    val page: PageMetaDto = PageMetaDto(),
)

@Serializable
data class PageMetaDto(
    @SerialName("next_cursor") val nextCursor: String? = null,
    @SerialName("has_more") val hasMore: Boolean = false,
)

@Serializable
data class DeviceDto(
    val id: Long,
    @SerialName("public_id") val publicId: String,
    @SerialName("class_id") val classId: Long? = null,
    val status: String,
    @SerialName("is_online") val isOnline: Boolean = false,
    val label: String? = null,
    @SerialName("app_version") val appVersion: String? = null,
    @SerialName("last_seen_at") val lastSeenAt: String? = null,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class DevicePageDto(
    val items: List<DeviceDto> = emptyList(),
    val page: PageMetaDto = PageMetaDto(),
)

@Serializable
data class BindDeviceRequestDto(
    @SerialName("pairing_code") val pairingCode: String,
    @SerialName("class_id") val classId: Long,
)

@Serializable
data class NotificationDto(
    val id: Long,
    @SerialName("class_id") val classId: Long,
    val title: String,
    val body: String,
    val category: String,
    val priority: String,
    val status: String,
    val version: Int,
    @SerialName("published_at") val publishedAt: String? = null,
    @SerialName("valid_from") val validFrom: String,
    @SerialName("valid_until") val validUntil: String,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class NotificationPageDto(
    val items: List<NotificationDto> = emptyList(),
    val page: PageMetaDto = PageMetaDto(),
)

@Serializable
data class NotificationCreateRequestDto(
    @SerialName("class_id") val classId: Long,
    val title: String,
    val body: String,
    val category: String,
    val priority: String,
)

@Serializable
data class PasswordChangeRequestDto(
    @SerialName("current_password") val currentPassword: String,
    @SerialName("new_password") val newPassword: String,
)

@Serializable
data class ErrorResponseDto(
    val code: String? = null,
    val message: String? = null,
    @SerialName("request_id") val requestId: String? = null,
)

val ClassNoticeJson: Json = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    // client_type has a Kotlin default; without this the field would be omitted
    // and the server would fall back to web_admin instead of desktop_teacher.
    encodeDefaults = true
}
