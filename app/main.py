import pandas as pd
import boto3
import os
import io
import logging
from fastapi import FastAPI, Depends, Request, Form, BackgroundTasks, UploadFile, File
from fastapi.responses import HTMLResponse, Response, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app import job_store, models
from app.db_config import get_db, init_db
from app.models import User, UserRole
from app.schemas import MigrationJob, DBConfig
from app.job_store import create_job, update_job, get_jobs, job_status
from app.migration import execute_migration
from app.database import get_engine
from app.aws_utils import assume_role, create_s3_client
from app.dynamodb_utils import create_table_if_not_exists, insert_items

init_db()

app = FastAPI()
templates = Jinja2Templates(directory="templates")

app.mount("/static", StaticFiles(directory="static"), name="static")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.post("/register")
async def register_user(username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    # In a real app, use passlib to hash the password here!
    new_user = User(username=username, hashed_password=password) 
    db.add(new_user)
    db.commit()
    return {"message": "User created successfully"}

@app.post("/add-role")
async def add_role(
    display_name: str = Form(...),
    username: str = Form(...), 
    app_type: str = Form(...),
    # ✅ Change these to Optional (None) so they don't crash on DB saves
    role_arn: str = Form(None), 
    external_id: str = Form(None),
    db_host: str = Form(None),
    db_user: str = Form(None),
    db_pass: str = Form(None),
    db_name: str = Form(None),
    snowflake_account: str = Form(None),
    private_key_content: str = Form(None),
    private_key_passphrase: str = Form(None),
    db: Session = Depends(get_db)
):
    print(f"DEBUG: Attempting to save role for user: '{username}'")

    user = db.query(User).filter(User.username == username).first()
    if not user:
        return {"error": "User not found"}
    
    # ✅ Create the role with ALL possible fields
    new_role = UserRole(
        display_name=display_name,
        app_type=app_type,
        role_arn=role_arn, 
        external_id=external_id,
        db_host=db_host,
        db_user=db_user,
        db_pass=db_pass,
        db_name=db_name,
        # If you added these to your models.py:
        snowflake_account=snowflake_account,
        private_key_content=private_key_content,
        private_key_passphrase=private_key_passphrase,
        user_id=user.id
    )
    
    db.add(new_role)
    db.commit()
    return {"message": f"{display_name} Connection to {app_type} saved successfully!"}

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    # ✅ Check for a session cookie
    username = request.cookies.get("username")
    
    # If NO cookie is found, force the user to the login page
    if not username:
        return RedirectResponse(url="/login")
        
    # If they are logged in, show the dashboard
    return templates.TemplateResponse("index.html", {
        "request": request,
        "username": username,
        "jobs": get_jobs()
    })

# Route to show the Register Page
@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})

# 1. This shows the login page (GET)
@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

# 2. This handles the actual login logic (POST) - THIS IS WHAT'S MISSING
@app.post("/login")
async def handle_login(
    username: str = Form(...), 
    password: str = Form(...), 
    db: Session = Depends(get_db)
):
    # Verify user exists in the database
    user = db.query(User).filter(User.username == username, User.hashed_password == password).first()
    
    if not user:
        # Redirect back to login with an error message if it fails
        return RedirectResponse(url="/login?error=Invalid credentials", status_code=303)
    
    # SUCCESS: Create a redirect to the dashboard
    response = RedirectResponse(url="/", status_code=303)
    
    # Set a cookie so the browser remembers who you are
    response.set_cookie(key="username", value=username) 
    return response

@app.post("/upload", response_class=HTMLResponse)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    target_db: str = Form(...),
    target_host: str = Form(...),
    target_user: str = Form(""),
    target_password: str = Form(""),
    target_database: str = Form(...),
    table_name: str = Form(...)
):
    engine = None
    try:
        engine = get_engine(target_db, target_host, target_user, target_password, target_database)
        
        # ✅ PERFORMANCE: Process files in chunks to handle large datasets without crashing RAM
        chunk_size = 5000

        if file.filename.endswith(".csv"):

            reader = pd.read_csv(file.file, chunksize=chunk_size)

        elif file.filename.endswith(".xlsx"):

            reader = [pd.read_excel(file.file)]

        elif file.filename.endswith(".parquet"):

            file_bytes = file.file.read()

            df = pd.read_parquet(io.BytesIO(file_bytes))

            reader = [df]

        else:

            return templates.TemplateResponse(
                "index.html",
                {
                    "request": request,
                    "jobs": get_jobs(),
                    "message": "❌ Supported formats: CSV, Excel, Parquet"
                }
            )
        first_chunk = True
        total_rows = 0
        for chunk in reader:
            # ✅ Replace table on the first chunk, append for all subsequent chunks
            mode = "replace" if first_chunk else "append"
            chunk.to_sql(table_name, engine, if_exists=mode, index=False)
            total_rows += len(chunk)
            first_chunk = False

        message = f"✅ File loaded. {total_rows} rows inserted into {table_name}"

    except Exception as e:
        message = f"❌ Upload failed: {str(e)}"

    return templates.TemplateResponse("index.html", {
        "request": request,
        "jobs": get_jobs(),
        "message": message
    })

@app.post("/generate-upload-url")
async def generate_upload_url(
    username: str = Form(...),
    role_arn: str = Form(...),
    external_id: str = Form(...),
    bucket: str = Form(...),
    file_name: str = Form(...),
    region: str = Form(...),
    folder: str = Form(""),
    db: Session = Depends(get_db)
):
    allowed = db.query(UserRole).join(User).filter(
        User.username == username, 
        UserRole.role_arn == role_arn
    ).first()

    if not allowed:
        return JSONResponse(status_code=403, content={"error": "You are not authorized for this Role."})

    try:
        # Assume role in user account
        temp_creds = assume_role(role_arn, external_id)

        # Create S3 client using temporary credentials
        s3_client = create_s3_client(temp_creds, region)

        # Create object key
        object_key = f"{folder}/{file_name}" if folder else file_name

        # Generate pre-signed URL
        url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': bucket,
                'Key': object_key,
                'ContentType': 'application/octet-stream'
            },
            ExpiresIn=300
        )

        return {"success": True, "upload_url": url}

    except Exception as e:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(e)}
        )
    

@app.post("/load-from-s3")
async def load_from_s3(
    role_arn: str = Form(...),
    external_id: str = Form(...),
    bucket: str = Form(...),
    file_key: str = Form(...),
    region: str = Form(...),

    target_db: str = Form(...),
    target_host: str = Form(...),
    target_user: str = Form(""),
    target_password: str = Form(""),
    target_database: str = Form(...),
    table_name: str = Form(...)
):

    job = MigrationJob(
        job_id=0,   # temporary value
        source=DBConfig(
            db_type="s3",
            host="s3",
            user="",
            password="",
            database=bucket
        ),

        target=DBConfig(
            db_type=target_db,
            host=target_host,
            user=target_user,
            password=target_password,
            database=target_database
        ),

        table_names=[table_name]

    )

    job = create_job(job)

    try:

        creds = assume_role(role_arn, external_id)
        s3_client = create_s3_client(creds, region)

        obj = s3_client.get_object(
            Bucket=bucket,
            Key=file_key
        )

        file_stream = io.BytesIO(obj["Body"].read())

        if file_key.endswith(".csv"):

            df = pd.read_csv(file_stream)

        elif file_key.endswith(".xlsx"):

            df = pd.read_excel(file_stream)

        elif file_key.endswith(".parquet"):

            df = pd.read_parquet(file_stream)

        else:

            raise Exception("Supported formats: csv, xlsx, parquet")

        engine = get_engine(
            target_db,
            target_host,
            target_user,
            target_password,
            target_database
        )

        df.to_sql(
            table_name,
            engine,
            if_exists="replace",
            index=False
        )

        result_msg = f"Loaded {len(df)} rows into {table_name}"

        update_job(
            job.job_id,
            "completed",
            f"{len(df)} rows loaded from {file_key}"
        )

        return {
            "success": True,
            "message": result_msg
        }

    except Exception as e:

        update_job(job.job_id, "failed", str(e))

        return {
            "success": False,
            "message": str(e)
        }
    

@app.get("/get-my-roles")
async def get_my_roles(request: Request, db: Session = Depends(get_db)):
    username = request.cookies.get("username")
    if not username:
        return []
    
    # Query roles belonging to the logged-in user
    user = db.query(User).filter(User.username == username).first()
    if not user:
        return []
        
    return [{"role_arn": r.role_arn, "external_id": r.external_id} for r in user.roles]
    
@app.post("/submit")
async def submit_migration(
    background_tasks: BackgroundTasks,
    source_db: str = Form(...),
    source_id: str = Form(...),
    source_host: str = Form(None), 
    source_user: str = Form(None),
    source_password: str = Form(None),
    target_db: str = Form(...),
    target_host: str = Form(None),
    target_user: str = Form(None),
    target_password: str = Form(None),
    table_names: str = Form(...),
    username: str = Form(...),
    db: Session = Depends(get_db)
):
    
    if source_id.startswith("saved_"):
        role_id = source_id.replace("saved_", "")
        saved_role = db.query(UserRole).filter(UserRole.id == role_id).first()
        # ✅ Override the blanks with saved data
        s_host = saved_role.db_host
        s_user = saved_role.db_user
        s_pass = saved_role.db_pass
    else:
        s_host = source_host

    # ✅ Helper function to find saved credentials if input is blank
    def get_saved_creds(db_type, input_host, input_user, input_pass):
        if not input_host or not input_user:
            saved = db.query(UserRole).filter(
                UserRole.app_type.iloc[0].contains(db_type), # Matches 'PostgreSQL' to 'postgresql'
                UserRole.owner.has(username=username)
            ).first()
            if saved:
                return saved.db_host, saved.db_user, saved.db_pass, saved.db_name
        return input_host, input_user, input_pass, None

    # Resolve Source & Target
    s_host, s_user, s_pass, s_name = get_saved_creds(source_db, source_host, source_user, source_password)
    t_host, t_user, t_pass, t_name = get_saved_creds(target_db, target_host, target_user, target_password)

    # Now pass the resolved (saved or manual) credentials to the migration job
    job_id = job_store.create_job(f"Migration: {table_names}")
    background_tasks.add_task(
        execute_migration, job_id, 
        source_db, s_host, s_user, s_pass, s_name,
        target_db, t_host, t_user, t_pass, t_name, 
        table_names
    )
    return RedirectResponse(url="/", status_code=303)

def run_job(job_id: int):

    job = job_status.get(job_id)

    if not job:
        return

    # prevent rerun
    if job.status in ["running", "completed", "failed"]:
        return

    update_job(job_id, "running")

    result = execute_migration(job)

    if "error" in result.lower():
        update_job(job_id, "failed", result)
    else:
        update_job(job_id, "completed", result)