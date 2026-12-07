package com.classnotice.teacher

import com.classnotice.teacher.data.local.TokenStore
import com.classnotice.teacher.data.network.ApiClient
import com.classnotice.teacher.data.network.ApiResult
import com.classnotice.teacher.data.network.TokenHolder
import com.classnotice.teacher.data.repository.HomeRepository
import com.classnotice.teacher.data.repository.SessionRepository
import com.classnotice.teacher.data.repository.SessionState
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test

/**
 * Opt-in integration check for the Android network/session layer against a real
 * development server. It does not replace emulator/device validation and does
 * not exercise Android Keystore.
 *
 * Run with:
 *   CLASS_NOTICE_ANDROID_TEST_API_URL=http://127.0.0.1:8000 \
 *   CLASS_NOTICE_ANDROID_TEST_USERNAME=admin \
 *   CLASS_NOTICE_ANDROID_TEST_PASSWORD=... \
 *   ./gradlew :app:testDebugUnitTest --tests '*SessionRepositoryIntegrationTest'
 */
class SessionRepositoryIntegrationTest {
    @Test
    fun loginRestoreAndLogoutAgainstRealServer() = runBlocking {
        val baseUrl = System.getenv("CLASS_NOTICE_ANDROID_TEST_API_URL").orEmpty()
        val username = System.getenv("CLASS_NOTICE_ANDROID_TEST_USERNAME").orEmpty()
        val password = System.getenv("CLASS_NOTICE_ANDROID_TEST_PASSWORD").orEmpty()
        assumeTrue(
            "未配置 Android 集成测试服务器，跳过",
            baseUrl.isNotBlank() && username.isNotBlank() && password.isNotBlank(),
        )

        val tokenHolder = TokenHolder()
        val api = requireNotNull(ApiClient.create(baseUrl, tokenHolder)) {
            "无法解析测试服务器地址"
        }
        val store = MemoryTokenStore()
        val repository = SessionRepository(api, store, tokenHolder)

        repository.restore()
        assertTrue(repository.state.value is SessionState.LoggedOut)

        val login = repository.login(username, password)
        assertTrue(
            "login failed for user=$username at $baseUrl (passwordLength=${password.length}): ${login.message}",
            login.success,
        )
        assertTrue(
            repository.state.value is SessionState.Authenticated ||
                repository.state.value is SessionState.PasswordChangeRequired,
        )
        assertFalse(store.read().isNullOrBlank())

        val home = HomeRepository(api, tokenHolder)
        assertTrue(home.loadDevices() is ApiResult.Success)
        assertTrue(home.loadNotifications() is ApiResult.Success)

        repository.restore()
        assertTrue(
            repository.state.value is SessionState.Authenticated ||
                repository.state.value is SessionState.PasswordChangeRequired,
        )

        repository.logout()
        assertTrue(repository.state.value is SessionState.LoggedOut)
        assertTrue(store.read().isNullOrBlank())
    }

    private class MemoryTokenStore : TokenStore {
        private var token: String? = null

        override fun save(token: String) {
            this.token = token
        }

        override fun read(): String? = token

        override fun clear() {
            token = null
        }
    }
}
