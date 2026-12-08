pipeline {
  agent any
  // If GitHub cannot reach Jenkins, replace with: pollSCM('H/2 * * * *')
  triggers { githubPush() }
  stages {
    stage('Install') {
      steps { sh 'python3 -m venv .venv && .venv/bin/pip install -r requirements.txt' }
    }
    stage('Test') {
      steps { sh '.venv/bin/python -m pytest --junitxml=results.xml' }
    }
  }
  post { always { junit allowEmptyResults: true, testResults: 'results.xml' } }
}
