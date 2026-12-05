package com.classnotice.teacher.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val Ink = Color(0xFF18211E)
private val Paper = Color(0xFFF2F3EF)
private val LightSurface = Color(0xFFFFFFFF)
private val LightSurfaceVariant = Color(0xFFEDEFEA)
private val LightOutline = Color(0xFFD8DDD5)
private val Muted = Color(0xFF475467)
private val Danger = Color(0xFFB42318)

private val LightColors = lightColorScheme(
    primary = Ink,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFDDE5DF),
    onPrimaryContainer = Ink,
    secondary = Muted,
    onSecondary = Color.White,
    background = Paper,
    onBackground = Ink,
    surface = LightSurface,
    onSurface = Ink,
    surfaceVariant = LightSurfaceVariant,
    onSurfaceVariant = Muted,
    outline = LightOutline,
    error = Danger,
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFFE4EAE5),
    onPrimary = Ink,
    primaryContainer = Color(0xFF2C3933),
    onPrimaryContainer = Color(0xFFE4EAE5),
    secondary = Color(0xFFB8C4BC),
    onSecondary = Ink,
    background = Color(0xFF121816),
    onBackground = Color(0xFFE4EAE5),
    surface = Color(0xFF19211E),
    onSurface = Color(0xFFE4EAE5),
    surfaceVariant = Color(0xFF242D29),
    onSurfaceVariant = Color(0xFFB8C4BC),
    outline = Color(0xFF3B4741),
    error = Color(0xFFFFB4AB),
)

@Composable
fun ClassNoticeTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = Typography(),
        content = content,
    )
}
