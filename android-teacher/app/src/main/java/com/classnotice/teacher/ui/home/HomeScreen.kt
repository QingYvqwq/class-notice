package com.classnotice.teacher.ui.home

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.classnotice.teacher.domain.model.ClassSummary
import com.classnotice.teacher.domain.model.DeviceSummary
import com.classnotice.teacher.domain.model.TeacherUser
import com.classnotice.teacher.domain.model.describe
import com.classnotice.teacher.domain.model.notificationPriorityLabel
import com.classnotice.teacher.domain.model.notificationStatusLabel
import com.classnotice.teacher.domain.model.roleLabel
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    user: TeacherUser,
    classes: List<ClassSummary>,
    busy: Boolean,
    homeState: HomeUiState,
    onLogout: () -> Unit,
    onRefresh: () -> Unit,
    onBindDevice: (classId: Long, payload: String) -> Unit,
    onSendNotification: (
        classId: Long,
        title: String,
        body: String,
        category: String,
        priority: String,
    ) -> Unit,
    onClearBindFeedback: () -> Unit,
    onClearSendFeedback: () -> Unit,
    onClearNotice: () -> Unit,
) {
    var bindOpen by remember { mutableStateOf(false) }
    var sendOpen by remember { mutableStateOf(false) }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            text = "班级通知教师端",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold,
                        )
                        Text(
                            text = user.displayName,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                },
                actions = {
                    TextButton(
                        onClick = onLogout,
                        enabled = !busy,
                        modifier = Modifier.testTag("home_logout"),
                    ) {
                        Text("退出")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background,
                ),
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            if (homeState.error != null || homeState.notice != null) {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = if (homeState.error != null) {
                        MaterialTheme.colorScheme.errorContainer
                    } else {
                        MaterialTheme.colorScheme.primaryContainer
                    },
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Row(
                        modifier = Modifier.padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = homeState.error ?: homeState.notice.orEmpty(),
                            modifier = Modifier.weight(1f),
                            style = MaterialTheme.typography.bodySmall,
                        )
                        TextButton(onClick = onClearNotice) {
                            Text("关闭")
                        }
                    }
                }
            }

            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(modifier = Modifier.padding(18.dp)) {
                    Text(
                        text = "账号",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = user.displayName,
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.SemiBold,
                    )
                    Text(
                        text = "@${user.username} · 用户 #${user.id}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(12.dp))
                    HorizontalDivider(color = MaterialTheme.colorScheme.outline)
                    Spacer(Modifier.height(12.dp))
                    Text(
                        text = "角色与范围",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    if (user.roles.isEmpty()) {
                        Spacer(Modifier.height(6.dp))
                        Text(
                            text = "当前账号没有分配角色，请联系管理员。",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.error,
                        )
                    } else {
                        for (role in user.roles) {
                            Spacer(Modifier.height(8.dp))
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.Top,
                                horizontalArrangement = Arrangement.spacedBy(12.dp),
                            ) {
                                Text(
                                    text = roleLabel(role.roleCode),
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.Medium,
                                )
                                Text(
                                    text = if (role.scopes.isEmpty()) {
                                        "未分配范围"
                                    } else {
                                        role.scopes.joinToString("、") { it.describe() }
                                    },
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                }
            }

            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(modifier = Modifier.padding(18.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = "班级与教室",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        TextButton(onClick = onRefresh, enabled = !homeState.refreshing) {
                            Text(if (homeState.refreshing) "刷新中…" else "刷新状态")
                        }
                    }
                    if (classes.isEmpty()) {
                        Text(
                            text = "服务端没有返回可访问班级。请联系管理员分配范围或设备授权。",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
                        for ((index, classroom) in classes.withIndex()) {
                            if (index > 0) {
                                Spacer(Modifier.height(10.dp))
                                HorizontalDivider(color = MaterialTheme.colorScheme.outline)
                                Spacer(Modifier.height(10.dp))
                            }
                            val device = homeState.devices.firstOrNull {
                                it.classId == classroom.id && it.status == "active"
                            }
                            Text(
                                text = classroom.name,
                                style = MaterialTheme.typography.bodyLarge,
                                fontWeight = FontWeight.Medium,
                            )
                            Text(
                                text = "学校 #${classroom.schoolId} · 年级 #${classroom.gradeId} · 班级 #${classroom.id}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            Spacer(Modifier.height(4.dp))
                            Text(
                                text = deviceStatusText(device),
                                style = MaterialTheme.typography.bodyMedium,
                                color = when {
                                    device == null -> MaterialTheme.colorScheme.error
                                    device.isOnline -> MaterialTheme.colorScheme.primary
                                    else -> MaterialTheme.colorScheme.onSurfaceVariant
                                },
                            )
                            if (device != null) {
                                Text(
                                    text = buildString {
                                        append(device.label ?: "教室设备")
                                        append(" · 最后在线 ")
                                        append(formatLastSeen(device.lastSeenAt))
                                    },
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                    Spacer(Modifier.height(14.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(
                            onClick = { bindOpen = true },
                            modifier = Modifier.weight(1f),
                        ) {
                            Text("扫码绑定教室")
                        }
                        Button(
                            onClick = { sendOpen = true },
                            modifier = Modifier.weight(1f),
                            enabled = classes.isNotEmpty(),
                        ) {
                            Text("发送通知")
                        }
                    }
                }
            }

            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(modifier = Modifier.padding(18.dp)) {
                    Text(
                        text = "最近通知",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(8.dp))
                    if (homeState.notifications.isEmpty()) {
                        Text(
                            text = "当前没有可显示的通知。",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
                        for ((index, notification) in homeState.notifications.take(8).withIndex()) {
                            if (index > 0) {
                                Spacer(Modifier.height(8.dp))
                                HorizontalDivider(color = MaterialTheme.colorScheme.outline)
                                Spacer(Modifier.height(8.dp))
                            }
                            Text(
                                text = notification.title,
                                style = MaterialTheme.typography.bodyLarge,
                                fontWeight = FontWeight.Medium,
                            )
                            Text(
                                text = "${notificationPriorityLabel(notification.priority)} · " +
                                    "${notificationStatusLabel(notification.status)} · " +
                                    "v${notification.version}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            Text(
                                text = homepageClassLabel(classes, notification.classId),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }

            Surface(
                shape = RoundedCornerShape(12.dp),
                color = MaterialTheme.colorScheme.surfaceVariant,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(modifier = Modifier.padding(14.dp)) {
                    Text(
                        text = "当前能力",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = "已接入登录、会话恢复、班级范围、教室在线状态、班主任扫码绑定和通知发送。确认/转告、附件、WebSocket 实时同步仍为后续阶段。",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = "会话凭证：Android Keystore AES-GCM 加密存储。",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }

    if (bindOpen) {
        BindDeviceDialog(
            user = user,
            classes = classes,
            busy = homeState.bindBusy,
            error = homeState.bindError,
            success = homeState.bindSuccess,
            onDismiss = {
                bindOpen = false
                onClearBindFeedback()
            },
            onBind = onBindDevice,
            onClearFeedback = onClearBindFeedback,
        )
    }
    if (sendOpen) {
        SendNotificationDialog(
            classes = classes,
            busy = homeState.sendBusy,
            error = homeState.sendError,
            success = homeState.sendSuccess,
            onDismiss = {
                sendOpen = false
                onClearSendFeedback()
            },
            onSend = onSendNotification,
            onClearFeedback = onClearSendFeedback,
        )
    }
}

private fun deviceStatusText(device: DeviceSummary?): String = when {
    device == null -> "教室未绑定设备"
    device.isOnline -> "教室在线"
    else -> "教室离线"
}

private fun homepageClassLabel(classes: List<ClassSummary>, classId: Long): String =
    classes.firstOrNull { it.id == classId }?.name ?: "班级 #$classId"

private fun formatLastSeen(value: String?): String {
    if (value.isNullOrBlank()) {
        return "尚未上报"
    }
    val normalized = if (value.endsWith("Z") || value.contains("+")) value else "${value}Z"
    return runCatching {
        OffsetDateTime.parse(normalized)
            .atZoneSameInstant(ZoneId.systemDefault())
            .format(DateTimeFormatter.ofPattern("MM-dd HH:mm"))
    }.getOrDefault(value)
}
