pipeline {
    agent any

    stages {
        stage('Build Docker Image') {
            steps {
                sh 'docker build -t blog-app .'
            }
        }

        stage('Run Container') {
            steps {
                sh 'docker stop blog-container || true'
                sh 'docker rm blog-container || true'
                sh 'docker run -d -p 5000:5000 --name blog-container blog-app'
            }
        }
    }
}