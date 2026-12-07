package com.classnotice.teacher.ui.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.classnotice.teacher.data.network.ApiResult
import com.classnotice.teacher.data.repository.HomeRepository
import com.classnotice.teacher.domain.model.DeviceSummary
import com.classnotice.teacher.domain.model.EnrollmentParseResult
import com.classnotice.teacher.domain.model.NotificationSummary
import com.classnotice.teacher.domain.model.parseEnrollmentPayload
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class HomeUiState(
    val devices: List<DeviceSummary> = emptyList(),
    val notifications: List<NotificationSummary> = emptyList(),
    val refreshing: Boolean = false,
    val error: String? = null,
    val notice: String? = null,
    val bindBusy: Boolean = false,
    val bindError: String? = null,
    val bindSuccess: String? = null,
    val sendBusy: Boolean = false,
    val sendError: String? = null,
    val sendSuccess: String? = null,
)

class HomeViewModel(
    private val repository: HomeRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(HomeUiState())
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        loadDevices()
        loadNotifications()
    }

    fun loadDevices() {
        viewModelScope.launch {
            _uiState.update { it.copy(refreshing = true) }
            when (val result = repository.loadDevices()) {
                is ApiResult.Failure -> _uiState.update {
                    it.copy(refreshing = false, error = result.error.message)
                }
                is ApiResult.Success -> _uiState.update {
                    it.copy(devices = result.value, refreshing = false, error = null)
                }
            }
        }
    }

    fun loadNotifications() {
        viewModelScope.launch {
            when (val result = repository.loadNotifications()) {
                is ApiResult.Failure -> _uiState.update { it.copy(error = result.error.message) }
                is ApiResult.Success -> _uiState.update {
                    it.copy(notifications = result.value, error = null)
                }
            }
        }
    }

    fun bindDevice(classId: Long, rawPayload: String) {
        if (_uiState.value.bindBusy) {
            return
        }
        val parsed = parseEnrollmentPayload(rawPayload)
        if (parsed is EnrollmentParseResult.Failure) {
            _uiState.update { it.copy(bindError = parsed.message, bindSuccess = null) }
            return
        }
        val payload = (parsed as EnrollmentParseResult.Success).payload
        viewModelScope.launch {
            _uiState.update { it.copy(bindBusy = true, bindError = null, bindSuccess = null) }
            when (val result = repository.bindDevice(classId, payload.enrollmentId, payload.pairingCode)) {
                is ApiResult.Failure -> _uiState.update {
                    it.copy(bindBusy = false, bindError = result.error.message)
                }
                is ApiResult.Success -> {
                    _uiState.update {
                        it.copy(
                            bindBusy = false,
                            bindSuccess = "设备已绑定到所选班级，教室端将自动进入通知展示",
                            notice = "教室设备已绑定",
                        )
                    }
                    loadDevices()
                }
            }
        }
    }

    fun sendNotification(
        classId: Long,
        title: String,
        body: String,
        category: String,
        priority: String,
    ) {
        if (_uiState.value.sendBusy) {
            return
        }
        val cleanTitle = title.trim()
        val cleanBody = body.trim()
        if (cleanTitle.isEmpty() || cleanBody.isEmpty()) {
            _uiState.update { it.copy(sendError = "请填写通知标题和正文", sendSuccess = null) }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(sendBusy = true, sendError = null, sendSuccess = null) }
            when (
                val result = repository.sendNotification(
                    classId = classId,
                    title = cleanTitle,
                    body = cleanBody,
                    category = category,
                    priority = priority,
                )
            ) {
                is ApiResult.Failure -> _uiState.update {
                    it.copy(sendBusy = false, sendError = result.error.message)
                }
                is ApiResult.Success -> {
                    _uiState.update {
                        it.copy(
                            sendBusy = false,
                            sendSuccess = "通知已发布（v${result.value.version}）",
                            notice = "通知已发送到教室",
                        )
                    }
                    loadNotifications()
                }
            }
        }
    }

    fun clearBindFeedback() {
        _uiState.update { it.copy(bindError = null, bindSuccess = null) }
    }

    fun clearSendFeedback() {
        _uiState.update { it.copy(sendError = null, sendSuccess = null) }
    }

    fun clearNotice() {
        _uiState.update { it.copy(notice = null, error = null) }
    }

    class Factory(
        private val repository: HomeRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            require(modelClass.isAssignableFrom(HomeViewModel::class.java))
            return HomeViewModel(repository) as T
        }
    }
}
