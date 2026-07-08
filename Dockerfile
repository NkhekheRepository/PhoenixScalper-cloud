FROM freqtradeorg/freqtrade:stable

RUN pip install --no-cache-dir \
    joblib==1.5.3 \
    lightgbm==4.6.0

COPY strategies/ /freqtrade/strategies/
COPY ml/ /freqtrade/ml/
COPY core/ /freqtrade/core/
COPY scripts/ /freqtrade/scripts/

COPY scripts/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]

WORKDIR /freqtrade
