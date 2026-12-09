pipeline {
  agent any

  triggers {
    githubPush()
  }

  stages {
    stage('Environment Check') {
      steps {
        sh '''
          command -v python3
          python3 --version
          python3 -c "import ssl; print(ssl.OPENSSL_VERSION)"
        '''
      }
    }

    stage('Install') {
      steps {
        sh '''
          python3 -m venv --clear .venv
          .venv/bin/python -m pip install -r requirements.txt
        '''
      }
    }

    stage('Test') {
      steps {
        sh '.venv/bin/python -m pytest --junitxml=results.xml'
      }
    }
  }

  post {
    always {
      junit allowEmptyResults: true, testResults: 'results.xml'
    }
  }
}
