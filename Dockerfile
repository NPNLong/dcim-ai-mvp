FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY netbox-core/requirements.txt /tmp/requirements.txt
RUN sed -i 's/psycopg\[c,pool\]/psycopg[binary,pool]/' /tmp/requirements.txt \
 && pip install --no-cache-dir -r /tmp/requirements.txt
COPY plugin /opt/plugin
RUN pip install --no-cache-dir --no-deps /opt/plugin
COPY netbox-core/netbox /opt/netbox
WORKDIR /opt/netbox
RUN mkdir -p static && chown 1000:1000 static
ENV PYTHONPATH=/opt/plugin:/opt/runtime NETBOX_CONFIGURATION=compose_config DCIM_LAB=/run/lab
USER 1000:1000
CMD ["sh", "/opt/runtime/start.sh"]
