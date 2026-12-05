package com.classnotice.teacher

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.classnotice.teacher.ui.TeacherApp
import com.classnotice.teacher.ui.theme.ClassNoticeTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val container = (application as ClassNoticeApplication).container
        setContent {
            ClassNoticeTheme {
                TeacherApp(container)
            }
        }
    }
}
