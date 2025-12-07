// backend/routes/DatafetchingRoutes.js
const express = require('express');
const router = express.Router();
const {
    apiLimiter,
    validateOrigin,
    verifyApiKey
} = require('../middlewares/securityMiddleware');
const { getNetworkInfo } = require('../controllers/DatafetchingControllers');
const { changeMacAddress } = require('../controllers/macChangerController');

// Apply middleware
router.use(validateOrigin);
router.use(apiLimiter);

// Main endpoint
router.get('/network-info', verifyApiKey, getNetworkInfo);

// POST route for changing MAC address
router.post('/change-mac', changeMacAddress);
module.exports = router;