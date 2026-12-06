package com.classnotice.teacher.data.network

import com.classnotice.teacher.BuildConfig
import com.classnotice.teacher.data.local.ServerConfig
import java.util.concurrent.TimeUnit
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

object ApiClient {
    private const val PLACEHOLDER_BASE_URL = "http://127.0.0.1/"

    fun create(serverConfig: ServerConfig, tokenHolder: TokenHolder): ClassNoticeApi =
        create({ serverConfig.baseUrl }, tokenHolder)

    fun create(baseUrl: String, tokenHolder: TokenHolder): ClassNoticeApi =
        create({ baseUrl }, tokenHolder)

    private fun create(
        baseUrlProvider: () -> String,
        tokenHolder: TokenHolder,
    ): ClassNoticeApi {
        val logging = HttpLoggingInterceptor().apply {
            level = if (BuildConfig.DEBUG) {
                HttpLoggingInterceptor.Level.BASIC
            } else {
                HttpLoggingInterceptor.Level.NONE
            }
            redactHeader("Authorization")
        }

        val client = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(60, TimeUnit.SECONDS)
            .addInterceptor(BaseUrlInterceptor(baseUrlProvider))
            .addInterceptor(AuthInterceptor(tokenHolder))
            .addInterceptor(logging)
            .build()

        return Retrofit.Builder()
            .baseUrl(PLACEHOLDER_BASE_URL)
            .client(client)
            .addConverterFactory(ClassNoticeJson.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(ClassNoticeApi::class.java)
    }
}

private class BaseUrlInterceptor(
    private val baseUrlProvider: () -> String,
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val base = baseUrlProvider().toHttpUrlOrNull()
            ?: return chain.proceed(chain.request())
        val original = chain.request()
        val prefix = base.encodedPath.trimEnd('/')
        val path = original.url.encodedPath
        val combinedPath = if (prefix.isEmpty()) path else "$prefix$path"
        val newUrl = original.url.newBuilder()
            .scheme(base.scheme)
            .host(base.host)
            .port(base.port)
            .encodedPath(combinedPath)
            .build()
        return chain.proceed(original.newBuilder().url(newUrl).build())
    }
}

private class AuthInterceptor(
    private val tokenHolder: TokenHolder,
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val token = tokenHolder.token
        val request = if (token.isNullOrBlank()) {
            chain.request()
        } else {
            chain.request().newBuilder()
                .header("Authorization", "Bearer $token")
                .build()
        }
        return chain.proceed(request)
    }
}
