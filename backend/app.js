const express = require("express");
const cors = require("cors");
const connectToDatabase = require("./models/db");
const authRoutes = require("./routes/auth"); // Import auth routes
const scanRoutes = require('./routes/scan'); 
const session = require("express-session");
const passport = require("passport");
const GoogleStrategy = require("passport-google-oauth20").Strategy;
const User = require("./models/User"); // Ensure you have User model

const app = express();
app.use(cors()); // Enable CORS
app.use(express.json()); // Middleware to parse JSON bodies

connectToDatabase(); // Connect to the database

app.use("/api/auth", authRoutes); // Use auth routes

app.use("/api", scanRoutes); // Use scan routes

app.get("/", (req, res) => {
  res.send("Backend server is running!");
});

// Configure session
app.use(
  session({ secret: "your_secret_key", resave: false, saveUninitialized: true })
);

// Initialize Passport
app.use(passport.initialize());
app.use(passport.session());

// Configure Google Strategy
passport.use(
  new GoogleStrategy(
    {
      clientID: process.env.GOOGLE_CLIENT_ID,
      clientSecret: process.env.GOOGLE_CLIENT_SECRET,
      callbackURL: "/api/auth/google/callback",
    },
    async (accessToken, refreshToken, profile, done) => {
      try {
        // Check if user already exists
        let user = await User.findOne({ googleId: profile.id });
        if (!user) {
          // Create a new user if not exists
          user = await new User({
            name: profile.displayName,
            email: profile.emails[0].value,
            googleId: profile.id,
          }).save();
        }
        done(null, user);
      } catch (error) {
        done(error, null);
      }
    }
  )
);

// Serialize user
passport.serializeUser((user, done) => {
  done(null, user.id);
});

// Deserialize user
passport.deserializeUser(async (id, done) => {
  const user = await User.findById(id);
  done(null, user);
});

// Google Auth Routes
app.get(
  "/api/auth/google",
  passport.authenticate("google", { scope: ["profile", "email"] })
);

app.get(
  "/api/auth/google/callback",
  passport.authenticate("google", { failureRedirect: "/login" }),
  (req, res) => {
    // Successful authentication, redirect home.
    res.redirect("http://localhost:5173/home");
  }
);

const PORT = process.env.PORT || 3000; // Ensure this is set correctly
app.listen(PORT, () => {
  console.log(`Server is running on http://localhost:${PORT}/`);
});
