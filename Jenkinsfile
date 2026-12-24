// Runs a command on both Linux/Mac and Windows agents
def run(String cmd) {
    if (isUnix()) { sh cmd } else { bat cmd }
}

pipeline {
    agent any

    // Check GitHub for new commits about every 2 minutes
    triggers { pollSCM('H/2 * * * *') }

    // Two builds must not deploy at the same time
    options { disableConcurrentBuilds() }

    environment {
        IMAGE = 'smart-city-traffic'
        CONTAINER = 'smart-city-traffic'
    }

    stages {
        stage('Checkout') {
            steps { checkout scm }
        }

        stage('Install dependencies') {
            steps {
                script {
                    env.PY = isUnix() ? '.venv/bin/python' : '.venv\\Scripts\\python.exe'
                    run(isUnix() ? 'python3 -m venv .venv' : 'python -m venv .venv')
                    run("${env.PY} -m pip install -r requirements.txt")
                }
            }
        }

        stage('Syntax check') {
            steps { script { run("${env.PY} -m compileall -q -x \"[.]venv\" .") } }
        }

        stage('Tests') {
            steps { script { run("${env.PY} -m pytest -v") } }
        }

        stage('Docker build') {
            steps { script { run("docker build -t ${env.IMAGE} .") } }
        }

        stage('Deploy') {
            steps {
                script {
                    // APP_ENV_FILE: path to the .env file on the Jenkins machine (not in Git)
                    def envFile = env.APP_ENV_FILE ? "--env-file \"${env.APP_ENV_FILE}\"" : ''
                    // "docker rm" fails on the first run, so we only take its status
                    def remove = "docker rm -f ${env.CONTAINER}"
                    if (isUnix()) { sh(script: remove, returnStatus: true) }
                    else { bat(script: remove, returnStatus: true) }

                    run("docker run -d --name ${env.CONTAINER} --restart unless-stopped " +
                        "--add-host=host.docker.internal:host-gateway -p 5000:5000 ${envFile} ${env.IMAGE}")
                }
            }
        }

        stage('HTTP check') {
            steps {
                // Only checks the web page, so live MQTT data is not needed
                retry(10) {
                    sleep 3
                    script {
                        run("${env.PY} -c \"import urllib.request; urllib.request.urlopen('http://localhost:5000/', timeout=5)\"")
                    }
                }
            }
        }
    }

    post {
        failure {
            script {
                def logs = "docker logs --tail 50 ${env.CONTAINER}"
                if (isUnix()) { sh(script: logs, returnStatus: true) }
                else { bat(script: logs, returnStatus: true) }
            }
        }
    }
}
