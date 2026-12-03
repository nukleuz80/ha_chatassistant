ARG BUILD_FROM
FROM ${BUILD_FROM}

# Asterisk with PJSIP, WebRTC (DTLS-SRTP) and the manager interface
RUN apk add --no-cache asterisk asterisk-srtp jq \
    && rm -rf /etc/asterisk/*

COPY run.sh /run.sh
RUN chmod a+x /run.sh

CMD ["/run.sh"]
