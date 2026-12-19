"""AWS Lambda handler powered by Mangum wrapping the WarmWindow 2.0 FastAPI app."""
from mangum import Mangum

from .main import app

handler = Mangum(app, lifespan="off")
