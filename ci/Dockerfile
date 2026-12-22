FROM docker:29-cli AS cli
FROM jenkins/jenkins:lts-jdk21
USER root
COPY --from=cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=cli /usr/local/libexec/docker/cli-plugins/ /usr/local/libexec/docker/cli-plugins/
RUN apt-get update && apt-get install -y --no-install-recommends python3 git curl && rm -rf /var/lib/apt/lists/* && docker compose version && docker buildx version
USER jenkins
RUN jenkins-plugin-cli --plugins workflow-aggregator git github pipeline-stage-view
