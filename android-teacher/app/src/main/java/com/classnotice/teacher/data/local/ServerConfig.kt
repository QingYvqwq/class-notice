package com.classnotice.teacher.data.local

import android.content.Context
import com.classnotice.teacher.BuildConfig
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.OkHttpClient
import okhttp3.Request

data class ServerTestResult(
    val success: Boolean,
    val message: String,
)

class ServerConfig(context: Context) {
    private val preferences = context.applicationContext.getSharedPreferences(
        PREFERENCES_NAME,
        Context.MODE_PRIVATE,
    )

    val packagedDefaultUrl: String =
        normalizeServerUrl(BuildConfig.API_BASE_URL) ?: DEFAULT_SERVER_URL

    @Volatile
    var baseUrl: String = normalizeServerUrl(
        preferences.getString(SERVER_URL_KEY, null),
    ) ?: packagedDefaultUrl
        private set

    val isPackagedDefault: Boolean
        get() = baseUrl == packagedDefaultUrl

    /**
     * Saves the normalized server URL. Returns null when the input is invalid.
     * The URL is not a secret; it is stored in ordinary preferences so the last
     * endpoint survives restarts.
     */
    fun save(value: String): String? {
        val normalized = normalizeServerUrl(value) ?: return null
        preferences.edit().putString(SERVER_URL_KEY, normalized).apply()
        baseUrl = normalized
        return normalized
    }

    fun reset(): String {
        preferences.edit().remove(SERVER_URL_KEY).apply()
        baseUrl = packagedDefaultUrl
        return baseUrl
    }

    suspend fun testConnection(value: String): ServerTestResult =
        withContext(Dispatchers.IO) {
            val normalized = normalizeServerUrl(value)
                ?: return@withContext ServerTestResult(
                    false,
                    "请输入以 http:// 或 https:// 开头的服务器地址",
                )
            val base = normalized.toHttpUrlOrNull()
                ?: return@withContext ServerTestResult(false, "服务器地址格式不正确")
            val healthUrl = base.newBuilder()
                .addPathSegments("health/ready")
                .build()
            val client = OkHttpClient.Builder()
                .connectTimeout(8, TimeUnit.SECONDS)
                .readTimeout(8, TimeUnit.SECONDS)
                .build()
            try {
                client.newCall(Request.Builder().url(healthUrl).get().build()).execute().use { response ->
                    if (!response.isSuccessful) {
                        return@withContext ServerTestResult(
                            false,
                            "服务端返回 HTTP ${response.code}",
                        )
                    }
                    val body = response.body?.string().orEmpty()
                    val status = runCatching {
                        Json.parseToJsonElement(body)
                            .jsonObject["status"]
                            ?.jsonPrimitive
                            ?.content
                    }.getOrNull()
                    if (status == "ok") {
                        ServerTestResult(true, "服务端连接正常")
                    } else {
                        ServerTestResult(false, "服务端已响应，但健康检查格式不符合预期")
                    }
                }
            } catch (error: Exception) {
                ServerTestResult(
                    false,
                    "无法连接服务器：${error.message ?: "请检查地址、网络和证书"}",
                )
            }
        }

    private companion object {
        const val PREFERENCES_NAME = "class_notice_server"
        const val SERVER_URL_KEY = "server_base_url"
    }
}
