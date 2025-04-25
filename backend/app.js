const express = require("express");
const session = require("express-session");
const passport = require("passport");
const dotenv = require("dotenv");
const cors = require("cors");
const connectDB = require("./config/db");
const authRoutes = require("./routes/authRoutes");

dotenv.config();

const app = express();

// Initialize passport
app.use(passport.initialize());
app.use(passport.session()); // Add this line to enable session support

// Middleware
app.use(express.json());
app.use(cors());

// Configure session
app.use(session({
  secret: 'your-secret-key', // Replace with your own secret
  resave: false,
  saveUninitialized: true,
}));

// Connect to MongoDB
connectDB();

// Routes
app.use("/auth", authRoutes);

app.use("/", (req, res) => {
  res.send("<h1>API is running...</h1>");
});

// Start the server
const PORT = process.env.PORT || 5000;
app.listen(PORT, () => console.log(`Server running on port ${PORT}`));
