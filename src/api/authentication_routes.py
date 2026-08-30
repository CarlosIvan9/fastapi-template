
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPAuthorizationCredentials



router = APIRouter()


# Create routes:
# 1- ask code (inputs are email, db session, and request) -> returns a response with the code or an error message
#       * checks if user exists in the database, generate 6 digit code, store the code in the codes table ad send the code to the user email via ethereal smttp
# 2- verify code (inputs are email, db session, request, and the code)
#       * checks if the code is valid and not expired. if so, create a jwt token, store it in the sessions table, and return the token to the user
# 3- logout (inputs are db session, request, and the token) 
#       * checks if the token is valid and not expired, then sets the token to expired.