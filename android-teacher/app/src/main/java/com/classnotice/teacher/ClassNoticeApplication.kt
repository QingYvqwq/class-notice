package com.classnotice.teacher

import android.app.Application

class ClassNoticeApplication : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
