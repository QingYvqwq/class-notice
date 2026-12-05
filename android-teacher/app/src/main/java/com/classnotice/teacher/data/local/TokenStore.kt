package com.classnotice.teacher.data.local

interface TokenStore {
    fun save(token: String)

    fun read(): String?

    fun clear()
}
