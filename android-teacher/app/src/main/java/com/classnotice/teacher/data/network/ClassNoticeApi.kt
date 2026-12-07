package com.classnotice.teacher.data.network

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface ClassNoticeApi {
    @POST("api/v1/auth/login")
    suspend fun login(@Body request: LoginRequestDto): LoginResponseDto

    @GET("api/v1/auth/me")
    suspend fun me(): UserDto

    @POST("api/v1/auth/logout")
    suspend fun logout()

    @PATCH("api/v1/auth/password")
    suspend fun changePassword(@Body request: PasswordChangeRequestDto)

    @GET("api/v1/classes")
    suspend fun classes(
        @Query("limit") limit: Int = 100,
        @Query("cursor") cursor: String? = null,
    ): ClassPageDto

    @GET("api/v1/devices")
    suspend fun devices(
        @Query("limit") limit: Int = 100,
    ): DevicePageDto

    @POST("api/v1/device-enrollments/{enrollmentId}/bind")
    suspend fun bindDevice(
        @Path(value = "enrollmentId", encoded = true) enrollmentId: String,
        @Body request: BindDeviceRequestDto,
    ): DeviceDto

    @GET("api/v1/notifications")
    suspend fun notifications(
        @Query("limit") limit: Int = 50,
        @Query("cursor") cursor: String? = null,
    ): NotificationPageDto

    @POST("api/v1/notifications")
    suspend fun createNotification(
        @Body request: NotificationCreateRequestDto,
    ): NotificationDto

    @POST("api/v1/notifications/{notificationId}/publish")
    suspend fun publishNotification(
        @Path("notificationId") notificationId: Long,
    ): NotificationDto
}
