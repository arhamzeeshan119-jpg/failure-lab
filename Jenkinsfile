pipeline {
  agent any

  parameters {
    choice(name: 'FAILURE_MODE', choices: [
        'none',
        'tf_js_add',
        'tf_js_multiply',
        'tf_js_even',
        'tf_js_evens',
        'tf_js_throws',
        'tf_py_assert',
        'tf_py_exception',
        'be_js_paren',
        'be_js_end',
        'be_js_token',
        'be_js_ref',
        'be_py_paren',
        'be_py_indent',
        'be_docker_typo',
        'dc_npm_etarget',
        'dc_npm_404',
        'dc_npm_eresolve',
        'dc_pip_nodist',
        'dc_pip_badver',
        'dc_pip_conflict',
        'dc_py_module',
        'dc_node_module',
        'ft_js_random',
        'ft_js_timing',
        'ft_js_clock',
        'ft_py_random',
        'ft_py_timing',
        'inf_dns',
        'inf_conn_timeout',
        'inf_conn_refused',
        'inf_tool_missing',
        'inf_credentials',
        'inf_stage_timeout',
        'inf_node_heap',
        'inf_container_oom',
        'inf_registry',
        'inf_bad_image'
    ], description: 'Which failure to produce. "none" = a normal passing build.')
  }

  options {
    timeout(time: 25, unit: 'MINUTES')
    buildDiscarder(logRotator(numToKeepStr: '50'))
  }

  environment { IMAGE = 'failure-lab' }

  stages {
    stage('Checkout') {
      steps { checkout scm }
    }

    // Neutral name on purpose: the log must not reveal which failure was chosen
    stage('Prepare Workspace') {
      // reset any change left over from the previous build, then apply this build's failure
      steps { sh 'set +x; git reset -q --hard; git clean -q -fd; node inject.js "$FAILURE_MODE" > /dev/null' }
    }

    stage('Check External Services') {
      steps {
        script {
          def m = params.FAILURE_MODE
          if (m == 'inf_dns') {
            sh 'curl --fail https://this-site-does-not-exist.invalid'
          } else if (m == 'inf_conn_timeout') {
            sh 'curl --fail --max-time 5 http://10.255.255.1'
          } else if (m == 'inf_conn_refused') {
            sh 'curl --fail http://localhost:9'
          } else if (m == 'inf_tool_missing') {
            sh 'vercell --version'
          } else if (m == 'inf_credentials') {
            withCredentials([string(credentialsId: 'deploy-token-prod', variable: 'TOKEN')]) { sh 'echo ok' }
          } else if (m == 'inf_stage_timeout') {
            timeout(time: 5, unit: 'SECONDS') { sh 'sleep 30' }
          } else if (m == 'inf_node_heap') {
            sh '''docker run --rm node:20-alpine node --max-old-space-size=32 -e "const a=[];while(true){a.push(new Array(100000).fill('x'))}"'''
          } else if (m == 'inf_container_oom') {
            sh '''docker run --rm --memory=16m --memory-swap=16m node:20-alpine node -e "const a=[];while(true){a.push(Buffer.alloc(1048576,1))}"'''
          } else {
            sh 'docker version --format "{{.Server.Version}}"'
          }
        }
      }
    }

    stage('Node Install') {
      steps { sh 'docker build --target node-deps -t $IMAGE:node-deps .' }
    }

    stage('Node Test') {
      steps { sh 'docker build --build-arg RUN_ID=$BUILD_NUMBER --target node-test -t $IMAGE:node-test .' }
    }

    stage('Node Build') {
      steps { sh 'docker build --target node-build -t $IMAGE:node-build .' }
    }

    stage('Python Install') {
      steps { sh 'docker build --target py-deps -t $IMAGE:py-deps .' }
    }

    stage('Python Test') {
      steps { sh 'docker build --build-arg RUN_ID=$BUILD_NUMBER --target py-test -t $IMAGE:py-test .' }
    }

    stage('Build Docker Image') {
      steps { sh 'docker build --target runtime -t $IMAGE:$BUILD_NUMBER .' }
    }
  }

  post {
    success { echo 'Pipeline succeeded' }
    failure { echo 'Pipeline FAILED' }
  }
}
