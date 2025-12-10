#!/bin/bash

set -e

echo "🔵 Starting local SIEM project..."

# 0. Start Go MAC Changer server (requires sudo)
echo "🟣 Starting Go MAC Changer server..."
cd "/media/predator/New Volume/React/SIEM/backend/scripts"

if [ -f "Mac_changer.go" ]; then
    echo "🔐 Starting Go server with elevated privileges..."
    sudo -E go run Mac_changer.go &
    GO_PID=$!
    sleep 2 # Give Go server time to initialize
else
    echo "❌ Go server file not found! Skipping MAC changer functionality."
fi

# 1. Start Express.js backend
echo "🟠 Starting Express.js backend..."
cd "/media/predator/New Volume/React/SIEM/backend"
npx nodemon &
EXPRESS_PID=$!
sleep 1 # Short delay for Express to initialize

# 2. Start React frontend
echo "🟢 Starting React frontend..."
cd "/media/predator/New Volume/React/SIEM/frontend"
npm run dev &
REACT_PID=$!

# Trap CTRL+C to clean up processes
trap "kill $GO_PID $EXPRESS_PID $REACT_PID 2> /dev/null" SIGINT

echo "✅ All services started! Press Ctrl+C to stop."

# Keep script running while services are active
wait