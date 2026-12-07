package com.classnotice.teacher

import com.classnotice.teacher.domain.model.EnrollmentParseResult
import com.classnotice.teacher.domain.model.parseEnrollmentPayload
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class EnrollmentPayloadTest {
    @Test
    fun parsesClassroomEnrollmentPayload() {
        val result = parseEnrollmentPayload(
            "class-notice://enroll?enrollment=abc-123&code=pair%2Bcode",
        )
        assertTrue(result is EnrollmentParseResult.Success)
        val payload = (result as EnrollmentParseResult.Success).payload
        assertEquals("abc-123", payload.enrollmentId)
        assertEquals("pair+code", payload.pairingCode)
    }

    @Test
    fun rejectsWrongSchemeAndMissingFields() {
        assertTrue(parseEnrollmentPayload("https://example.test/enroll?x=1") is EnrollmentParseResult.Failure)
        assertTrue(parseEnrollmentPayload("class-notice://enroll?enrollment=abc") is EnrollmentParseResult.Failure)
        assertTrue(parseEnrollmentPayload("") is EnrollmentParseResult.Failure)
    }
}
