package com.classnotice.teacher

import android.content.Context
import com.classnotice.teacher.data.local.KeystoreTokenStore
import com.classnotice.teacher.data.network.ApiClient
import com.classnotice.teacher.data.network.TokenHolder
import com.classnotice.teacher.data.repository.SessionRepository

class AppContainer(context: Context) {
    val tokenHolder = TokenHolder()
    private val tokenStore = KeystoreTokenStore(context)
    private val api = ApiClient.create(BuildConfig.API_BASE_URL, tokenHolder)
    val sessionRepository = SessionRepository(api, tokenStore, tokenHolder)
}
