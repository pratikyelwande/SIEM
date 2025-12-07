const rateLimit = require('express-rate-limit');
const apiLimiter = rateLimit({
    windowMs: 15 * 60 * 1000, // 15 minutes
    max: 100, // Limit each IP to 100 requests per windowMs
    message: 'Too many requests from this IP, please try again after 15 minutes'
});

// server/middlewares/securityMiddleware.js
const validateOrigin = (req, res, next) => {
    const allowedOrigins = [
        'http://localhost:3000',  // Default React port
        'http://localhost:5173',  // Vite/React default port
        'https://www.getpostman.com' // For Postman web version
    ];

    const origin = req.headers.origin;

    // Allow requests with no origin (like Postman desktop)
    if (!origin || allowedOrigins.includes(origin)) {
        res.header('Access-Control-Allow-Origin', origin || '*');
        next();
    } else {
        res.status(403).json({ error: 'Origin not allowed' });
    }
};

// Verify API key (if using)
const verifyApiKey = (req, res, next) => {
    const apiKey = req.headers['x-api-key'];

    if (apiKey === process.env.API_KEY) {
        next();
    } else {
        res.status(401).json({ error: 'Invalid API key' });
    }
};

module.exports = {
    apiLimiter,
    validateOrigin,
    verifyApiKey
};