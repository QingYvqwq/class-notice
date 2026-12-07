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
import com.classnotice.teacher.domain.model.notificationCategoryLabel
import com.classnotice.teacher.domain.model.notificationPriorityLabel

private val CATEGORIES = listOf("homework", "teaching", "exam", "temporary", "school", "other")
private val PRIORITIES = listOf("normal", "important", "urgent")

@Composable
fun SendNotificationDialog(
    classes: List<ClassSummary>,
    busy: Boolean,
    error: String?,
    success: String?,
    onDismiss: () -> Unit,
    onSend: (
        classId: Long,
        title: String,
        body: String,
        category: String,
        priority: String,
    ) -> Unit,
    onClearFeedback: () -> Unit,
) {
    var selectedClassId by remember(classes) { mutableStateOf(classes.firstOrNull()?.id) }
    var title by remember { mutableStateOf("") }
    var body by remember { mutableStateOf("") }
    var category by remember { mutableStateOf("other") }
    var priority by remember { mutableStateOf("normal") }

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
                    text = "发送班级通知",
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(
                    text = "通知创建后会立即发布到所选班级的教室端。服务端按优先级使用默认有效期。",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )

                if (classes.isEmpty()) {
                    Text(
                        text = "当前账号没有可发布通知的班级。请联系管理员分配班级范围。",
                        color = MaterialTheme.colorScheme.error,
                    )
                } else {
                    Text("班级", style = MaterialTheme.typography.labelMedium)
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        for (classroom in classes) {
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
                    OutlinedTextField(
                        value = title,
                        onValueChange = {
                            title = it
                            onClearFeedback()
                        },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("标题") },
                        singleLine = true,
                        enabled = !busy,
                    )
                    OutlinedTextField(
                        value = body,
                        onValueChange = {
                            body = it
                            onClearFeedback()
                        },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("正文") },
                        minLines = 4,
                        maxLines = 8,
                        enabled = !busy,
                    )
                    Text("分类", style = MaterialTheme.typography.labelMedium)
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        for (value in CATEGORIES) {
                            FilterChip(
                                selected = category == value,
                                onClick = { category = value },
                                label = { Text(notificationCategoryLabel(value)) },
                                enabled = !busy,
                            )
                        }
                    }
                    Text("优先级", style = MaterialTheme.typography.labelMedium)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        for (value in PRIORITIES) {
                            FilterChip(
                                selected = priority == value,
                                onClick = { priority = value },
                                label = { Text(notificationPriorityLabel(value)) },
                                enabled = !busy,
                            )
                        }
                    }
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
                            onSend(classId, title, body, category, priority)
                        },
                        enabled = !busy &&
                            selectedClassId != null &&
                            title.isNotBlank() &&
                            body.isNotBlank() &&
                            success == null,
                        modifier = Modifier.padding(start = 8.dp),
                    ) {
                        Text(if (busy) "正在发送…" else "发送")
                    }
                }
            }
        }
    }
}
