FROM grafana/grafana:11.6.11
USER root
RUN grafana cli --pluginsDir /opt/infinity plugins install yesoreyeram-infinity-datasource 4.1.8
# The runtime UID must be able to traverse the plugin tree and execute its backend.
RUN chmod -R a+rX /opt/infinity
ENV GF_PATHS_PLUGINS=/opt/infinity
USER 472
