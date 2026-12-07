FROM python:3.13-alpine
WORKDIR /app
COPY server.py .
RUN mkdir /data && chown nobody /data
USER nobody
ENV EXPENSE_DB=/data/expenses.db
VOLUME ["/data"]
EXPOSE 8000
CMD ["python", "server.py"]
