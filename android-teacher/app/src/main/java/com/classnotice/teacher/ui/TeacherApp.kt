package com.classnotice.teacher.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.foundation.layout.fillMaxSize
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.classnotice.teacher.data.repository.SessionState
import com.classnotice.teacher.ui.auth.AuthViewModel
import com.classnotice.teacher.ui.auth.ChangePasswordScreen
import com.classnotice.teacher.ui.auth.LoginScreen
import com.classnotice.teacher.ui.home.HomeScreen

@Composable
fun TeacherApp(container: com.classnotice.teacher.AppContainer) {
    val factory = remember(container) {
        AuthViewModel.Factory(container.sessionRepository, container.serverConfig)
    }
    val viewModel: AuthViewModel = viewModel(factory = factory)
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        viewModel.refreshSessionWhenResumed()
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
                onLogin = viewModel::login,
                onClearError = viewModel::clearError,
                onToggleServerSettings = viewModel::toggleServerSettings,
                onTestServer = viewModel::testServer,
                onSaveServer = viewModel::saveServer,
                onResetServer = viewModel::resetServer,
            )

            is SessionState.PasswordChangeRequired -> ChangePasswordScreen(
                busy = uiState.busy,
                error = uiState.error,
                displayName = session.user.displayName,
                onSubmit = viewModel::changePassword,
                onLogout = viewModel::logout,
            )

            is SessionState.Authenticated -> HomeScreen(
                user = session.user,
                classes = session.classes,
                busy = uiState.busy,
                onLogout = viewModel::logout,
            )

            is SessionState.Error -> SessionErrorScreen(
                message = session.message,
                onRetry = viewModel::retryRestore,
                onClearSession = viewModel::clearLocalSession,
            )
        }
    }
}
