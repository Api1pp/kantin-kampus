pipeline {
    agent any
    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 20, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }
    triggers { githubPush() }
    stages {
        stage('Checkout SCM') {
            steps {
                deleteDir()
                checkout scm
                script { currentBuild.description = sh(script: 'git rev-parse HEAD', returnStdout: true).trim() }
            }
        }
        stage('Syntax & Integrity Test') {
            steps {
                sh '''
                    set -eu
                    python3 -m py_compile backend/app.py backend/wsgi.py backend/test_app.py
                    docker compose -p kantin-kampus -f docker-compose.yml config -q
                '''
            }
        }
        stage('Build & Scale Deploy') {
            steps {
                sh '''
                    set -eu
                    docker compose -p kantin-kampus -f docker-compose.yml up -d --build --scale backend=2 --wait --wait-timeout 180
                    docker compose -p kantin-kampus -f docker-compose.yml ps
                    ids=$(docker compose -p kantin-kampus -f docker-compose.yml ps -q backend)
                    test "$(echo "$ids" | grep -c .)" -eq 2
                '''
            }
        }
        stage('Health Check Verification') {
            steps {
                sh '''
                    set -eu
                    docker run --rm --network kantin-kampus_app-net curlimages/curl:8.12.1 -fsS --retry 5 --retry-all-errors --max-time 10 -i http://frontend/health
                '''
            }
        }
    }
}
