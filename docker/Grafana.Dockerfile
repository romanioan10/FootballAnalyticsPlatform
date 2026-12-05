FROM grafana/grafana:11.6.11
USER root
RUN grafana cli --pluginsDir /opt/infinity plugins install yesoreyeram-infinity-datasource 4.1.8
ENV GF_PATHS_PLUGINS=/opt/infinity
USER 472
