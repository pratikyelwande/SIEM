import { createSlice, type PayloadAction } from "@reduxjs/toolkit";
import type { User } from "@/lib/api";

interface AuthState {
  isAuthenticated: boolean;
  user: User | null;
}
const initialState: AuthState = { isAuthenticated: false, user: null };
const auth = createSlice({
  name: "auth",
  initialState,
  reducers: {
    loginSuccess: (_, action: PayloadAction<User>) => ({
      isAuthenticated: true,
      user: action.payload,
    }),
    logout: () => initialState,
  },
});
export const { loginSuccess, logout } = auth.actions;
export default auth.reducer;
