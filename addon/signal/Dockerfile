ARG BUILD_FROM
FROM ${BUILD_FROM}

# The image runs as the user signal-api; /data of the app belongs to root,
# so run.sh prepares the folder as root and then starts the image's s6 init.
USER root
COPY run.sh /run.sh
RUN chmod a+x /run.sh

ENTRYPOINT ["/run.sh"]
