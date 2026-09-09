"""Contains the logic for the authentication endpoints."""


# Authentication

## atributes:
### db session
### jwt information
### smtp information

## methods:
### generate authentication code to be sent to the user
### send code to user via email
### store code in database with expiration time
### verify code provided by user
### create JWT token for authenticated user and store it in database
### verify JWT token provided by user
### deactivate old sessions when a new session is created, and store it in db
### logout user by deactivating the session and deactivating the JWT token from the database
### check if active sessions expired and deactivate them.
