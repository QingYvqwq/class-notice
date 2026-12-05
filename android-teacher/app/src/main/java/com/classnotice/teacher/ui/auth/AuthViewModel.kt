package com.classnotice.teacher.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.classnotice.teacher.data.repository.SessionRepository
import com.classnotice.teacher.data.repository.SessionState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AuthUiState(
    val session: SessionState = SessionState.Loading,
    val busy: Boolean = false,
    val error: String? = null,
)

class AuthViewModel(
    private val repository: SessionRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            repository.state.collect { session ->
                _uiState.update { it.copy(session = session) }
            }
        }
        viewModelScope.launch {
            repository.restore()
        }
    }

    fun login(username: String, password: String) {
        val trimmedUsername = username.trim()
        if (trimmedUsername.isBlank() || password.isBlank()) {
            _uiState.update { it.copy(error = "请输入用户名和密码") }
            return
        }
        if (_uiState.value.busy) {
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(busy = true, error = null) }
            val result = repository.login(trimmedUsername, password)
            _uiState.update {
                it.copy(
                    busy = false,
                    error = if (result.success) null else result.message,
                )
            }
        }
    }

    fun changePassword(currentPassword: String, newPassword: String) {
        if (currentPassword.isBlank() || newPassword.isBlank()) {
            _uiState.update { it.copy(error = "请输入当前密码和新密码") }
            return
        }
        if (currentPassword == newPassword) {
            _uiState.update { it.copy(error = "新密码不能与当前密码相同") }
            return
        }
        if (_uiState.value.busy) {
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(busy = true, error = null) }
            val result = repository.changePassword(currentPassword, newPassword)
            _uiState.update {
                it.copy(
                    busy = false,
                    error = if (result.success) null else result.message,
                )
            }
        }
    }

    fun logout() {
        viewModelScope.launch {
            _uiState.update { it.copy(busy = true, error = null) }
            repository.logout()
            _uiState.update { it.copy(busy = false) }
        }
    }

    fun retryRestore() {
        viewModelScope.launch {
            repository.restore()
        }
    }

    /**
     * Revalidates the server session when the app returns to the foreground.
     * This catches administrator session revocation or account disabling even
     * when the user has not triggered another API action yet.
     */
    fun refreshSessionWhenResumed() {
        when (_uiState.value.session) {
            is SessionState.Authenticated, is SessionState.PasswordChangeRequired -> {
                viewModelScope.launch { repository.restore() }
            }
            else -> Unit
        }
    }

    fun clearLocalSession() {
        viewModelScope.launch {
            repository.clearLocalSession()
        }
    }

    fun clearError() {
        _uiState.update { it.copy(error = null) }
    }

    class Factory(
        private val repository: SessionRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            require(modelClass.isAssignableFrom(AuthViewModel::class.java))
            return AuthViewModel(repository) as T
        }
    }
}
