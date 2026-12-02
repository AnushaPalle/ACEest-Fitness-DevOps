
pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
    }

    environment {
        DOCKERHUB_REPO = 'anushapalle/aceest-fitness'
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Install Dependencies and Test') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/pip install --upgrade pip
                    .venv/bin/pip install -r requirements.txt
                    .venv/bin/python -m pytest -v --junitxml=test-results.xml
                '''
            }
            post {
                always {
                    junit allowEmptyResults: true,
                          testResults: 'test-results.xml'
                }
            }
        }

        stage('SonarQube Analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarScanner'

                    withSonarQubeEnv('SonarQube') {
                        withCredentials([
                            string(
                                credentialsId: 'sonarqube-token',
                                variable: 'SONAR_TOKEN'
                            )
                        ]) {
                            sh """
                                "${scannerHome}/bin/sonar-scanner"
                            """
                        }
                    }
                }
            }
        }

        stage('Build Docker Image') {
            steps {
                sh '''
                    docker build \
                      -t "$DOCKERHUB_REPO:$BUILD_NUMBER" \
                      -t "$DOCKERHUB_REPO:latest" .
                '''
            }
        }

        stage('Push to Docker Hub') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKERHUB_USERNAME',
                        passwordVariable: 'DOCKERHUB_TOKEN'
                    )
                ]) {
                    sh '''
                        set +x
                        printf '%s' "$DOCKERHUB_TOKEN" | \
                          docker login --username "$DOCKERHUB_USERNAME" --password-stdin

                        docker push "$DOCKERHUB_REPO:$BUILD_NUMBER"
                        docker push "$DOCKERHUB_REPO:latest"

                        docker logout
                    '''
                }
            }
        }

        stage('Deploy to Kubernetes') {
            steps {
                withCredentials([
                    file(
                        credentialsId: 'kubeconfig-aceest',
                        variable: 'KUBECONFIG'
                    )
                ]) {
                    script {
                        def image = "${env.DOCKERHUB_REPO}:${env.BUILD_NUMBER}"

                        try {
                            sh """
                                sed 's|image: anushapalle/aceest-fitness:latest|image: ${image}|' \
                                  k8s/deployment.yaml > deployment-ci.yaml

                                kubectl apply -f deployment-ci.yaml \
                                  -f k8s/service.yaml

                                kubectl rollout status deployment/aceest-fitness \
                                  -n aceest --timeout=180s
                            """
                        } catch (err) {
                            echo 'Deployment failed. Attempting rollback...'

                            sh '''
                                kubectl rollout undo deployment/aceest-fitness \
                                  -n aceest || true
                            '''

                            throw err
                        } finally {
                            sh 'rm -f deployment-ci.yaml'
                        }
                    }
                }
            }
        }

        stage('Verify Deployment') {
            steps {
                withCredentials([
                    file(
                        credentialsId: 'kubeconfig-aceest',
                        variable: 'KUBECONFIG'
                    )
                ]) {
                    sh '''
                        kubectl get deployments -n aceest
                        kubectl get pods -n aceest
                        kubectl get services -n aceest
                    '''
                }
            }
        }
    }

    post {
        success {
            echo 'ACEest Fitness CI/CD pipeline completed successfully!'
        }
        failure {
            echo 'ACEest Fitness CI/CD pipeline failed. Check the stage logs.'
        }
    }
}

