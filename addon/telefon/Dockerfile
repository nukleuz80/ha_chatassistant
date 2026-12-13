ARG BUILD_FROM
FROM ${BUILD_FROM}

# Asterisk with PJSIP, WebRTC (DTLS-SRTP) and the manager interface (pinned to Alpine 3.22)
RUN apk add --no-cache \
    asterisk=20.11.1-r6 \
    asterisk-srtp=20.11.1-r6 \
    jq=1.8.2-r0 \
    && rm -rf /etc/asterisk/*

COPY run.sh /run.sh
RUN chmod a+x /run.sh

CMD ["/run.sh"]
