package com.classnotice.teacher.ui.home

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import com.classnotice.teacher.domain.model.ClassSummary
import com.classnotice.teacher.domain.model.TeacherUser

@Composable
fun BindDeviceDialog(
    user: TeacherUser,
    classes: List<ClassSummary>,
    busy: Boolean,
    error: String?,
    success: String?,
    onDismiss: () -> Unit,
    onBind: (classId: Long, payload: String) -> Unit,
    onClearFeedback: () -> Unit,
) {
    val homeroomClasses = remember(classes, user.id) {
        classes.filter { it.homeroomTeacherId == user.id }
            .sortedBy { it.name }
    }
    var selectedClassId by remember(homeroomClasses) {
        mutableStateOf(homeroomClasses.firstOrNull()?.id)
    }
    var payload by remember { mutableStateOf("") }

    Dialog(onDismissRequest = onDismiss) {
        Surface(
            shape = MaterialTheme.shapes.large,
            color = MaterialTheme.colorScheme.surface,
        ) {
            Column(
                modifier = Modifier
                    .heightIn(max = 720.dp)
                    .verticalScroll(rememberScrollState())
                    .padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(
                    text = "扫码绑定教室设备",
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(
                    text = "请用当前班主任账号扫描教室端生成的配对二维码。只有该班级当前班主任可以完成绑定。",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )

                if (homeroomClasses.isEmpty()) {
                    Text(
                        text = "当前账号不是任何班级的班主任。请先在管理端创建班级并把该账号设为班主任。",
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                } else {
                    Text("绑定到班级", style = MaterialTheme.typography.labelMedium)
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        for (classroom in homeroomClasses) {
                            FilterChip(
                                selected = selectedClassId == classroom.id,
                                onClick = {
                                    selectedClassId = classroom.id
                                    onClearFeedback()
                                },
                                label = { Text(classroom.name) },
                            )
                        }
                    }
                    QrScannerPanel(onDecoded = { decoded ->
                        payload = decoded
                        onClearFeedback()
                    })
                    OutlinedTextField(
                        value = payload,
                        onValueChange = {
                            payload = it
                            onClearFeedback()
                        },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("配对内容（可粘贴）") },
                        placeholder = { Text("class-notice://enroll?enrollment=...&code=...") },
                        minLines = 2,
                        maxLines = 4,
                        enabled = !busy,
                    )
                }

                error?.let {
                    Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                }
                success?.let {
                    Text(it, color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.bodyMedium)
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End,
                ) {
                    OutlinedButton(onClick = onDismiss, enabled = !busy) {
                        Text(if (success != null) "完成" else "取消")
                    }
                    Button(
                        onClick = {
                            val classId = selectedClassId ?: return@Button
                            onBind(classId, payload)
                        },
                        enabled = !busy && selectedClassId != null && payload.isNotBlank() && success == null,
                        modifier = Modifier.padding(start = 8.dp),
                    ) {
                        Text(if (busy) "正在绑定…" else "确认绑定")
                    }
                }
                TextButton(
                    onClick = onDismiss,
                    enabled = !busy,
                ) {
                    Text("关闭")
                }
            }
        }
    }
}
