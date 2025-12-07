const express = require("express");
const dotenv = require("dotenv");
const passport = require('passport');
const cors = require("cors");
const connectDB = require("./config/db");
// const passportSetup = require('./config/passport-setup');
const authRoutes = require("./routes/authRoutes");
const DatafetchingRoutes = require('./routes/DatafetchingRoutes');
dotenv.config();

const app = express();

// Initialize passport
app.use(passport.initialize());

// Middleware
app.use(express.json());
app.use(cors());

// Connect to MongoDB
connectDB();

// Routes
app.use("/auth", authRoutes);
app.use('/api', DatafetchingRoutes);


// Start the server
const PORT = process.env.PORT || 5000;
app.listen(PORT, () => console.log(`Server running on port ${PORT}`));