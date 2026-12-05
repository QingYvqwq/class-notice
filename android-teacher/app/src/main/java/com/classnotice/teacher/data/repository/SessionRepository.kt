package com.classnotice.teacher.data.repository

import com.classnotice.teacher.data.local.TokenStore
import com.classnotice.teacher.data.network.ApiResult
import com.classnotice.teacher.data.network.ClassNoticeApi
import com.classnotice.teacher.data.network.LoginRequestDto
import com.classnotice.teacher.data.network.PasswordChangeRequestDto
import com.classnotice.teacher.data.network.TokenHolder
import com.classnotice.teacher.data.network.apiCall
import com.classnotice.teacher.domain.model.ClassSummary
import com.classnotice.teacher.domain.model.TeacherUser
import com.classnotice.teacher.domain.model.toDomain
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.withContext

sealed interface SessionState {
    data object Loading : SessionState

    data class LoggedOut(val message: String? = null) : SessionState

    data class PasswordChangeRequired(val user: TeacherUser) : SessionState

    data class Authenticated(
        val user: TeacherUser,
        val classes: List<ClassSummary>,
    ) : SessionState

    data class Error(val message: String) : SessionState
}

data class AuthActionResult(
    val success: Boolean,
    val message: String? = null,
)

class SessionRepository(
    private val api: ClassNoticeApi?,
    private val tokenStore: TokenStore,
    private val tokenHolder: TokenHolder,
) {
    private val _state = MutableStateFlow<SessionState>(SessionState.Loading)
    val state: StateFlow<SessionState> = _state.asStateFlow()

    suspend fun restore() {
        val activeApi = api ?: run {
            _state.value = SessionState.Error(CONFIGURATION_ERROR)
            return
        }
        _state.value = SessionState.Loading
        val token = withContext(Dispatchers.IO) {
            runCatching { tokenStore.read() }.getOrNull()
        }
        if (token.isNullOrBlank()) {
            tokenHolder.token = null
            _state.value = SessionState.LoggedOut()
            return
        }
        tokenHolder.token = token
        when (val result = apiCall { activeApi.me() }) {
            is ApiResult.Success -> handleUser(result.value.toDomain())
            is ApiResult.Failure -> {
                if (result.error.statusCode == 401) {
                    clearSession("登录状态已失效，请重新登录")
                } else {
                    _state.value = SessionState.Error(result.error.message)
                }
            }
        }
    }

    suspend fun login(username: String, password: String): AuthActionResult {
        val activeApi = api ?: return AuthActionResult(false, CONFIGURATION_ERROR)
        val result = apiCall {
            activeApi.login(LoginRequestDto(username = username, password = password))
        }
        return when (result) {
            is ApiResult.Failure -> AuthActionResult(false, result.error.message)
            is ApiResult.Success -> {
                val response = result.value
                val token = response.accessToken?.takeIf { it.isNotBlank() }
                    ?: return AuthActionResult(false, "服务端未返回有效会话凭证")
                try {
                    withContext(Dispatchers.IO) { tokenStore.save(token) }
                } catch (error: Exception) {
                    tokenHolder.token = null
                    return AuthActionResult(false, "无法安全保存会话：${error.message ?: "未知错误"}")
                }
                tokenHolder.token = token
                val user = response.user.toDomain()
                if (user.mustChangePassword) {
                    _state.value = SessionState.PasswordChangeRequired(user)
                    AuthActionResult(true)
                } else {
                    when (val classes = loadClasses(activeApi)) {
                        is ApiResult.Success -> {
                            _state.value = SessionState.Authenticated(user, classes.value)
                            AuthActionResult(true)
                        }
                        is ApiResult.Failure -> {
                            if (classes.error.statusCode == 401) {
                                clearSession("登录状态已失效，请重新登录")
                            } else {
                                _state.value = SessionState.Error(classes.error.message)
                            }
                            AuthActionResult(false, classes.error.message)
                        }
                    }
                }
            }
        }
    }

    suspend fun changePassword(
        currentPassword: String,
        newPassword: String,
    ): AuthActionResult {
        val activeApi = api ?: return AuthActionResult(false, CONFIGURATION_ERROR)
        val user = when (val current = _state.value) {
            is SessionState.PasswordChangeRequired -> current.user
            is SessionState.Authenticated -> current.user
            else -> return AuthActionResult(false, "当前没有可修改的登录会话")
        }
        val result = apiCall {
            activeApi.changePassword(
                PasswordChangeRequestDto(
                    currentPassword = currentPassword,
                    newPassword = newPassword,
                ),
            )
        }
        return when (result) {
            is ApiResult.Failure -> {
                if (result.error.statusCode == 401) {
                    clearSession("登录状态已失效，请重新登录")
                }
                AuthActionResult(false, result.error.message)
            }
            is ApiResult.Success -> {
                val updated = user.copy(mustChangePassword = false)
                when (val classes = loadClasses(activeApi)) {
                    is ApiResult.Success -> {
                        _state.value = SessionState.Authenticated(updated, classes.value)
                        AuthActionResult(true)
                    }
                    is ApiResult.Failure -> {
                        _state.value = SessionState.Error(classes.error.message)
                        AuthActionResult(false, classes.error.message)
                    }
                }
            }
        }
    }

    suspend fun logout() {
        api?.let { activeApi ->
            apiCall { activeApi.logout() }
        }
        clearSession()
    }

    suspend fun clearLocalSession() {
        clearSession()
    }

    private suspend fun handleUser(user: TeacherUser) {
        if (user.mustChangePassword) {
            _state.value = SessionState.PasswordChangeRequired(user)
            return
        }
        val activeApi = api ?: run {
            _state.value = SessionState.Error(CONFIGURATION_ERROR)
            return
        }
        when (val classes = loadClasses(activeApi)) {
            is ApiResult.Success -> {
                _state.value = SessionState.Authenticated(user, classes.value)
            }
            is ApiResult.Failure -> {
                if (classes.error.statusCode == 401) {
                    clearSession("登录状态已失效，请重新登录")
                } else {
                    _state.value = SessionState.Error(classes.error.message)
                }
            }
        }
    }

    private suspend fun loadClasses(
        activeApi: ClassNoticeApi,
    ): ApiResult<List<ClassSummary>> {
        val items = mutableListOf<ClassSummary>()
        var cursor: String? = null
        var page = 0
        while (page < MAX_CLASS_PAGES) {
            val result = apiCall { activeApi.classes(limit = 100, cursor = cursor) }
            when (result) {
                is ApiResult.Failure -> return result
                is ApiResult.Success -> {
                    items += result.value.items.map { it.toDomain() }
                    val next = result.value.page.nextCursor
                    if (!result.value.page.hasMore || next.isNullOrBlank()) {
                        return ApiResult.Success(items)
                    }
                    cursor = next
                    page += 1
                }
            }
        }
        return ApiResult.Success(items)
    }

    private suspend fun clearSession(message: String? = null) {
        withContext(Dispatchers.IO) {
            runCatching { tokenStore.clear() }
        }
        tokenHolder.token = null
        _state.value = SessionState.LoggedOut(message)
    }

    private companion object {
        const val CONFIGURATION_ERROR =
            "安装包未配置有效的服务器地址，请联系管理员重新构建"
        const val MAX_CLASS_PAGES = 20
    }
}
