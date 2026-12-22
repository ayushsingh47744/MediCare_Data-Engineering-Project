# Overall KPIs

OVERALL_KPIS = """
SELECT * FROM overall_kpis
"""

# Hospital Analytics

HOSPITAL_ANALYTICS = """
SELECT * FROM hospital_analytics
ORDER BY total_billing DESC
LIMIT 100
"""

# Doctor Analytics

DOCTOR_ANALYTICS = """
SELECT * FROM doctor_analytics
ORDER BY total_admissions DESC
LIMIT 100
"""

# Medical Condition Analytics

MEDICAL_ANALYTICS = """
SELECT * FROM medical_condition_analytics
"""

# Insurance Analytics

INSURANCE_ANALYTICS = """
SELECT * FROM insurance_analytics
"""

# Monthly Analytics

MONTHLY_ANALYTICS = """
SELECT * FROM monthly_analytics
ORDER BY "year", "month"
"""

# Patient Analytics

PATIENT_ANALYTICS = """
SELECT * FROM patient_analytics
"""

# Admission Analytics

ADMISSION_ANALYTICS = """
SELECT * FROM admission_analytics
"""

# Laboratory Analytics

TEST_ANALYTICS = """
SELECT * FROM test_analytics
"""