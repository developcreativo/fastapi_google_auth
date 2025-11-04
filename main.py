"""
Ejemplo de integración de Google Auth en FastAPI
Este archivo muestra cómo implementar autenticación con Google y proteger endpoints
"""

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from google.oauth2 import id_token
from google.auth.transport import requests
import os
from typing import Optional
from pydantic import BaseModel

app = FastAPI(title="API con Google Auth", version="1.0.0")

# Configuración OAuth2
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "tu-client-id.apps.googleusercontent.com")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


# Modelos de datos
class UserInfo(BaseModel):
    """Información del usuario autenticado"""
    email: str
    name: str
    picture: Optional[str] = None
    google_id: str


class TokenData(BaseModel):
    """Datos del token"""
    token: str


# Función para verificar el token de Google
async def verify_google_token(token: str) -> UserInfo:
    """
    Verifica el token de ID de Google y retorna la información del usuario
    
    Args:
        token: Token de ID de Google recibido del frontend
        
    Returns:
        UserInfo: Información del usuario autenticado
        
    Raises:
        HTTPException: Si el token es inválido o ha expirado
    """
    try:
        # Verificar el token con Google
        idinfo = id_token.verify_oauth2_token(
            token, 
            requests.Request(), 
            GOOGLE_CLIENT_ID
        )
        
        # Verificar que el token es del cliente correcto
        if idinfo['aud'] != GOOGLE_CLIENT_ID:
            raise ValueError("Token de cliente incorrecto")
        
        # Extraer información del usuario
        user_info = UserInfo(
            email=idinfo.get('email'),
            name=idinfo.get('name'),
            picture=idinfo.get('picture'),
            google_id=idinfo.get('sub')
        )
        
        return user_info
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token inválido: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )


# Dependencia para obtener el usuario actual
async def get_current_user(token: str = Depends(oauth2_scheme)) -> UserInfo:
    """
    Dependencia de FastAPI para obtener el usuario autenticado
    
    Esta función se usa como dependencia en los endpoints protegidos
    """
    return await verify_google_token(token)


# Dependencia opcional para endpoints que pueden funcionar con o sin autenticación
async def get_current_user_optional(
    token: Optional[str] = Depends(oauth2_scheme)
) -> Optional[UserInfo]:
    """
    Dependencia opcional para obtener el usuario si está autenticado
    """
    if token is None:
        return None
    try:
        return await verify_google_token(token)
    except HTTPException:
        return None


# Endpoints públicos (no requieren autenticación)
@app.get("/")
async def root():
    """Endpoint público - No requiere autenticación"""
    return {
        "message": "API con Google Auth",
        "endpoints": {
            "public": "/",
            "protected": "/protected",
            "user_info": "/user/me",
            "optional_auth": "/optional"
        }
    }


@app.post("/auth/google")
async def google_auth(token_data: TokenData):
    """
    Endpoint para autenticar con Google
    
    El frontend envía el token de ID de Google aquí para validarlo
    En producción, deberías generar tu propio JWT después de validar
    """
    try:
        user_info = await verify_google_token(token_data.token)
        return {
            "message": "Autenticación exitosa",
            "user": user_info.dict(),
            # En producción, aquí generarías tu propio JWT
            "access_token": token_data.token  # Temporal - usar JWT propio
        }
    except HTTPException as e:
        raise e


# Endpoints protegidos (requieren autenticación)
@app.get("/protected")
async def protected_route(current_user: UserInfo = Depends(get_current_user)):
    """
    Endpoint protegido - Requiere autenticación con Google
    
    Solo usuarios autenticados pueden acceder a este endpoint
    """
    return {
        "message": "Este es un endpoint protegido",
        "user": current_user.dict(),
        "access": "granted"
    }


@app.get("/user/me")
async def get_current_user_info(current_user: UserInfo = Depends(get_current_user)):
    """
    Obtiene información del usuario autenticado
    """
    return {
        "user": current_user.dict(),
        "authenticated": True
    }


# Endpoint con autenticación opcional
@app.get("/optional")
async def optional_auth_route(
    current_user: Optional[UserInfo] = Depends(get_current_user_optional)
):
    """
    Endpoint con autenticación opcional
    
    Funciona tanto para usuarios autenticados como no autenticados
    """
    if current_user:
        return {
            "message": "Acceso como usuario autenticado",
            "user": current_user.dict()
        }
    else:
        return {
            "message": "Acceso como usuario anónimo",
            "user": None
        }


# Endpoint para verificar permisos específicos
def check_admin_role(user: UserInfo) -> bool:
    """
    Ejemplo de función para verificar roles/permisos
    En producción, esto consultaría una base de datos
    """
    # Lista de emails de administradores (en producción, usar BD)
    admin_emails = ["admin@example.com", "admin2@example.com"]
    return user.email in admin_emails


@app.get("/admin")
async def admin_route(current_user: UserInfo = Depends(get_current_user)):
    """
    Endpoint solo para administradores
    
    Requiere autenticación Y rol de administrador
    """
    if not check_admin_role(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos de administrador"
        )
    
    return {
        "message": "Acceso de administrador",
        "user": current_user.dict(),
        "admin": True
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

