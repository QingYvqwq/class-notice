package com.classnotice.teacher.ui

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.classnotice.teacher.data.repository.SessionState
import com.classnotice.teacher.ui.auth.AuthViewModel
import com.classnotice.teacher.ui.auth.ChangePasswordScreen
import com.classnotice.teacher.ui.auth.LoginScreen
import com.classnotice.teacher.ui.home.HomeScreen
import com.classnotice.teacher.ui.home.HomeViewModel
import kotlinx.coroutines.delay

@Composable
fun TeacherApp(container: com.classnotice.teacher.AppContainer) {
    val factory = remember(container) {
        AuthViewModel.Factory(container.sessionRepository, container.serverConfig)
    }
    val authViewModel: AuthViewModel = viewModel(factory = factory)
    val uiState by authViewModel.uiState.collectAsStateWithLifecycle()

    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        authViewModel.refreshSessionWhenResumed()
    }

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        when (val session = uiState.session) {
            SessionState.Loading -> SessionLoadingScreen()

            is SessionState.LoggedOut -> LoginScreen(
                busy = uiState.busy,
                error = uiState.error,
                sessionMessage = session.message,
                serverUrl = uiState.serverUrl,
                defaultServerUrl = uiState.defaultServerUrl,
                serverSettingsExpanded = uiState.serverSettingsExpanded,
                serverBusy = uiState.serverBusy,
                serverMessage = uiState.serverMessage,
                serverMessageIsError = uiState.serverMessageIsError,
                onLogin = authViewModel::login,
                onClearError = authViewModel::clearError,
                onToggleServerSettings = authViewModel::toggleServerSettings,
                onTestServer = authViewModel::testServer,
                onSaveServer = authViewModel::saveServer,
                onResetServer = authViewModel::resetServer,
            )

            is SessionState.PasswordChangeRequired -> ChangePasswordScreen(
                busy = uiState.busy,
                error = uiState.error,
                displayName = session.user.displayName,
                onSubmit = authViewModel::changePassword,
                onLogout = authViewModel::logout,
            )

            is SessionState.Authenticated -> {
                val homeFactory = remember(container) {
                    HomeViewModel.Factory(container.homeRepository)
                }
                val homeViewModel: HomeViewModel = viewModel(factory = homeFactory)
                val homeState by homeViewModel.uiState.collectAsStateWithLifecycle()
                LaunchedEffect(homeViewModel, session.user.id) {
                    homeViewModel.refresh()
                    while (true) {
                        delay(20_000)
                        homeViewModel.loadDevices()
                    }
                }
                HomeScreen(
                    user = session.user,
                    classes = session.classes,
                    busy = uiState.busy,
                    homeState = homeState,
                    onLogout = authViewModel::logout,
                    onRefresh = homeViewModel::refresh,
                    onBindDevice = homeViewModel::bindDevice,
                    onSendNotification = homeViewModel::sendNotification,
                    onClearBindFeedback = homeViewModel::clearBindFeedback,
                    onClearSendFeedback = homeViewModel::clearSendFeedback,
                    onClearNotice = homeViewModel::clearNotice,
                )
            }

            is SessionState.Error -> SessionErrorScreen(
                message = session.message,
                onRetry = authViewModel::retryRestore,
                onClearSession = authViewModel::clearLocalSession,
            )
        }
    }
}
