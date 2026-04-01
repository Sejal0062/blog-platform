pipeline {
    agent any

    stages {
        

        stage('Build Docker Image') {
            steps {
                bat 'docker build -t blog-app .'
            }
        }

        stage('Run Container') {
            steps {
                bat 'docker stop blog-container || exit 0'
                bat 'docker rm blog-container || exit 0'
                bat 'docker run -d -p 5000:5000 --name blog-container blog-app'
            }
        }
    }
}