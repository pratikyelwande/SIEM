const passport = require('passport');
const GoogleStrategy = require('passport-google-oauth20').Strategy;
const User = require('../models/User'); // Adjust the path as necessary
const dotenv = require('dotenv');
dotenv.config();

passport.use(new GoogleStrategy({
  clientID: process.env.GOOGLE_CLIENT_ID,
  clientSecret: process.env.GOOGLE_CLIENT_SECRET,
  callbackURL: "/auth/google/callback"
},
async (accessToken, refreshToken, profile, done) => {
  try {
    let user = await User.findOne({ googleId: profile.id });
    if (user) {
      done(null, user);
    } else {
      user = await new User({
        googleId: profile.id,
        name: profile.displayName, // Use displayName for the name field
        email: profile.emails[0].value, // Ensure email is captured
      }).save();
      done(null, user);
    }
  } catch (err) {
    console.error(err);
    done(err, null);
  }
}));
