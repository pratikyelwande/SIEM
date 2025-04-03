@echo off
REM Install dependencies for the backend
echo Installing dependencies for the backend...
cd backend
npm install
cd ..

REM Install dependencies for the frontend
echo Installing dependencies for the frontend...
cd frontend
npm install
cd ..

REM Start the backend server in a new terminal window
echo Starting the backend server...
start "Backend Server" cmd /k "cd backend && npm start"

REM Start the frontend server in a new terminal window
echo Starting the frontend server...
start "Frontend Server" cmd /k "cd frontend && npm run dev"
