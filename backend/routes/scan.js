const express = require('express');
const { scan } = require('../controllers/scanController');

const router = express.Router();

router.get('/scan', scan);

module.exports = router;