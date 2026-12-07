package com.classnotice.teacher.data.repository

import com.classnotice.teacher.data.network.ApiError
import com.classnotice.teacher.data.network.ApiResult
import com.classnotice.teacher.data.network.BindDeviceRequestDto
import com.classnotice.teacher.data.network.ClassNoticeApi
import com.classnotice.teacher.data.network.NotificationCreateRequestDto
import com.classnotice.teacher.data.network.TokenHolder
import com.classnotice.teacher.data.network.apiCall
import com.classnotice.teacher.domain.model.DeviceSummary
import com.classnotice.teacher.domain.model.NotificationSummary
import com.classnotice.teacher.domain.model.toDomain

class HomeRepository(
    private val api: ClassNoticeApi,
    private val tokenHolder: TokenHolder,
) {
    suspend fun loadDevices(): ApiResult<List<DeviceSummary>> {
        if (tokenHolder.token.isNullOrBlank()) {
            return ApiResult.Failure(ApiError(401, "UNAUTHORIZED", "登录状态已失效，请重新登录"))
        }
        return when (val result = apiCall { api.devices() }) {
            is ApiResult.Failure -> result
            is ApiResult.Success -> ApiResult.Success(result.value.items.map { it.toDomain() })
        }
    }

    suspend fun loadNotifications(): ApiResult<List<NotificationSummary>> {
        if (tokenHolder.token.isNullOrBlank()) {
            return ApiResult.Failure(ApiError(401, "UNAUTHORIZED", "登录状态已失效，请重新登录"))
        }
        return when (val result = apiCall { api.notifications(limit = 50) }) {
            is ApiResult.Failure -> result
            is ApiResult.Success -> ApiResult.Success(result.value.items.map { it.toDomain() })
        }
    }

    suspend fun bindDevice(
        classId: Long,
        enrollmentId: String,
        pairingCode: String,
    ): ApiResult<DeviceSummary> {
        if (tokenHolder.token.isNullOrBlank()) {
            return ApiResult.Failure(ApiError(401, "UNAUTHORIZED", "登录状态已失效，请重新登录"))
        }
        return when (
            val result = apiCall {
                api.bindDevice(
                    enrollmentId,
                    BindDeviceRequestDto(pairingCode = pairingCode, classId = classId),
                )
            }
        ) {
            is ApiResult.Failure -> result
            is ApiResult.Success -> ApiResult.Success(result.value.toDomain())
        }
    }

    suspend fun sendNotification(
        classId: Long,
        title: String,
        body: String,
        category: String,
        priority: String,
    ): ApiResult<NotificationSummary> {
        if (tokenHolder.token.isNullOrBlank()) {
            return ApiResult.Failure(ApiError(401, "UNAUTHORIZED", "登录状态已失效，请重新登录"))
        }
        val created = apiCall {
            api.createNotification(
                NotificationCreateRequestDto(
                    classId = classId,
                    title = title,
                    body = body,
                    category = category,
                    priority = priority,
                ),
            )
        }
        val notification = when (created) {
            is ApiResult.Failure -> return created
            is ApiResult.Success -> created.value
        }
        return when (val published = apiCall { api.publishNotification(notification.id) }) {
            is ApiResult.Failure -> ApiResult.Failure(
                published.error.copy(
                    message = "通知已保存为草稿 #${notification.id}，但发布失败：${published.error.message}",
                ),
            )
            is ApiResult.Success -> ApiResult.Success(published.value.toDomain())
        }
    }
}
