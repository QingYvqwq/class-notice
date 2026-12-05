package com.classnotice.teacher.data.network

import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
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
}
