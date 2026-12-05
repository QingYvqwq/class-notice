package com.classnotice.teacher.data.network

import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.SerializationException
import retrofit2.HttpException

data class ApiError(
    val statusCode: Int?,
    val code: String,
    val message: String,
    val requestId: String? = null,
)

sealed interface ApiResult<out T> {
    data class Success<T>(val value: T) : ApiResult<T>

    data class Failure(val error: ApiError) : ApiResult<Nothing>
}

suspend fun <T> apiCall(block: suspend () -> T): ApiResult<T> {
    return try {
        ApiResult.Success(block())
    } catch (error: CancellationException) {
        throw error
    } catch (error: HttpException) {
        ApiResult.Failure(parseHttpError(error))
    } catch (_: IOException) {
        ApiResult.Failure(
            ApiError(
                statusCode = null,
                code = "NETWORK_ERROR",
                message = "无法连接服务器，请检查网络和服务端地址",
            ),
        )
    } catch (_: SerializationException) {
        ApiResult.Failure(
            ApiError(
                statusCode = null,
                code = "INVALID_RESPONSE",
                message = "服务器返回的数据格式不符合预期",
            ),
        )
    } catch (_: Exception) {
        ApiResult.Failure(
            ApiError(
                statusCode = null,
                code = "UNEXPECTED_ERROR",
                message = "发生未知错误，请稍后重试",
            ),
        )
    }
}

fun parseHttpError(error: HttpException): ApiError {
    val status = error.code()
    val rawBody = runCatching { error.response()?.errorBody()?.string() }.getOrNull()
    val parsed = rawBody
        ?.takeIf { it.isNotBlank() }
        ?.let {
            runCatching {
                ClassNoticeJson.decodeFromString<ErrorResponseDto>(it)
            }.getOrNull()
        }
    return ApiError(
        statusCode = status,
        code = parsed?.code ?: "HTTP_$status",
        message = parsed?.message ?: "请求失败（HTTP $status）",
        requestId = parsed?.requestId,
    )
}
