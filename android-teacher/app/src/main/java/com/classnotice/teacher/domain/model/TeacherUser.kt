package com.classnotice.teacher.domain.model

import com.classnotice.teacher.data.network.ClassDto
import com.classnotice.teacher.data.network.ScopeDto
import com.classnotice.teacher.data.network.UserDto

data class Scope(
    val type: String,
    val schoolId: Long? = null,
    val gradeId: Long? = null,
    val classId: Long? = null,
)

data class RoleAssignment(
    val roleCode: String,
    val scopes: List<Scope> = emptyList(),
)

data class TeacherUser(
    val id: Long,
    val username: String,
    val displayName: String,
    val status: String,
    val mustChangePassword: Boolean,
    val roles: List<RoleAssignment>,
)

data class ClassSummary(
    val id: Long,
    val schoolId: Long,
    val gradeId: Long,
    val homeroomTeacherId: Long?,
    val name: String,
)

fun UserDto.toDomain(): TeacherUser = TeacherUser(
    id = id,
    username = username,
    displayName = displayName,
    status = status,
    mustChangePassword = mustChangePassword,
    roles = roles.map { assignment ->
        RoleAssignment(
            roleCode = assignment.roleCode,
            scopes = assignment.scopes.map(ScopeDto::toDomain),
        )
    },
)

fun ScopeDto.toDomain(): Scope = Scope(
    type = scopeType,
    schoolId = schoolId,
    gradeId = gradeId,
    classId = classId,
)

fun ClassDto.toDomain(): ClassSummary = ClassSummary(
    id = id,
    schoolId = schoolId,
    gradeId = gradeId,
    homeroomTeacherId = homeroomTeacherId,
    name = name,
)

fun roleLabel(roleCode: String): String = when (roleCode) {
    "system_admin" -> "系统管理员"
    "school_admin" -> "学校管理员"
    "grade_admin" -> "年级管理员"
    "homeroom_teacher" -> "班主任"
    "subject_teacher" -> "任课教师"
    else -> roleCode
}

fun Scope.describe(): String = when (type) {
    "global" -> "全部范围"
    "school" -> "学校 #${schoolId ?: "-"}"
    "grade" -> "年级 #${gradeId ?: "-"}"
    "class" -> "班级 #${classId ?: "-"}"
    else -> type
}
