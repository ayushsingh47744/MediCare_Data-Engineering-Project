{
  "Comment": "MediCare Gold Data Validation Pipeline",
  "QueryLanguage": "JSONPath",
  "StartAt": "Execute Athena Query",
  "States": {
    "Execute Athena Query": {
      "Type": "Task",
      "Resource": "arn:aws:states:::athena:startQueryExecution.sync",
      "Parameters": {
        "QueryString": "SELECT CASE WHEN SUM(total_admissions) = 54860 AND SUM(total_billing) = 1404121599.97 THEN 'PASS' ELSE 'FAIL' END AS validation_status FROM medicare_gold_db.admission_analytics",
        "WorkGroup": "primary",
        "ResultConfiguration": {
          "OutputLocation": "s3://medicare-datalake/athena-results/"
        }
      },
      "Next": "Get Query Results",
      "Catch": [
        {
          "ErrorEquals": [
            "States.ALL"
          ],
          "Next": "Pipeline Failed"
        }
      ]
    },
    "Get Query Results": {
      "Type": "Task",
      "Resource": "arn:aws:states:::athena:getQueryResults",
      "Parameters": {
        "QueryExecutionId.$": "$.QueryExecution.QueryExecutionId"
      },
      "Next": "Validate Data",
      "Catch": [
        {
          "ErrorEquals": [
            "States.ALL"
          ],
          "Next": "Pipeline Failed"
        }
      ]
    },
    "Validate Data": {
      "Type": "Choice",
      "Choices": [
        {
          "Variable": "$.ResultSet.Rows[1].Data[0].VarCharValue",
          "StringEquals": "PASS",
          "Next": "Pipeline Success"
        }
      ],
      "Default": "Pipeline Failed"
    },
    "Pipeline Success": {
      "Type": "Succeed"
    },
    "Pipeline Failed": {
      "Type": "Fail",
      "Error": "MediCareValidationError",
      "Cause": "Athena execution or data validation failed"
    }
  }
}