import pandas as pd
import logging
from sqlalchemy import text, inspect
from app.database import get_engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CHUNK_SIZE = 5000


def execute_migration(job):

    results = []
    source_engine = None
    target_engine = None

    logger.info(f"Starting Migration Job {job.job_id}")

    try:

        source_engine = get_engine(
            job.source.db_type,
            job.source.host,
            job.source.user,
            job.source.password,
            job.source.database
        )

        target_engine = get_engine(
            job.target.db_type,
            job.target.host,
            job.target.user,
            job.target.password,
            job.target.database
        )

        inspector = inspect(source_engine)
        existing_tables = inspector.get_table_names()

        for table in job.table_names:

            if table not in existing_tables:
                msg = f"{table} not found in source"
                logger.warning(msg)
                results.append(msg)
                continue

            logger.info(f"Migrating {table}")

            query = text(f"SELECT * FROM {table}")

            chunks = pd.read_sql(query, source_engine, chunksize=CHUNK_SIZE)

            first = True
            total_rows = 0

            for chunk in chunks:

                for col in chunk.select_dtypes(include=['datetime64', 'datetimetz']).columns:
                    chunk[col] = chunk[col].dt.tz_localize(None)

                mode = "replace" if first else "append"

                chunk.to_sql(
                    table,
                    target_engine,
                    if_exists=mode,
                    index=False
                )

                total_rows += len(chunk)
                first = False

            results.append(f"{table}: {total_rows} rows migrated")

        return "Migration completed | " + " | ".join(results)

    except Exception as e:
        logger.exception("Migration failed")
        return f"Migration error: {str(e)}"

    finally:

        if source_engine:
            source_engine.dispose()

        if target_engine:
            target_engine.dispose()