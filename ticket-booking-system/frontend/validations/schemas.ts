import { z } from "zod";

export const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(6, "Password must be at least 6 characters"),
});

export const registerSchema = z.object({
  full_name: z.string().min(2, "Full name is required"),
  email: z.string().email("Enter a valid email address"),
  phone_number: z.string().optional(),
  password: z.string().min(6, "Password must be at least 6 characters"),
  role: z.enum(["customer", "organizer"]).default("customer"),
});

export const forgotPasswordSchema = z.object({
  email: z.string().email("Enter a valid email address"),
});

export const resetPasswordSchema = z.object({
  token: z.string().min(4, "Reset token is required"),
  new_password: z.string().min(6, "Password must be at least 6 characters"),
});

export const profileSchema = z.object({
  full_name: z.string().min(2, "Full name is required"),
  phone_number: z.string().optional(),
});

export const changePasswordSchema = z.object({
  current_password: z.string().min(1, "Current password is required"),
  new_password: z.string().min(6, "New password must be at least 6 characters"),
});

export const eventFormSchema = z.object({
  title: z.string().min(3, "Title must be at least 3 characters"),
  category: z.string().min(2, "Category is required"),
  venue_id: z.string().min(1, "Please select a venue"),
  description: z.string().min(10, "Description must be at least 10 characters"),
  image_url: z.string().optional(),
  start_datetime: z.string().min(1, "Start date & time is required"),
  end_datetime: z.string().min(1, "End date & time is required"),
  language: z.string().default("English"),
  age_limit: z.coerce.number().min(0).optional(),
  terms_and_conditions: z.string().optional(),
  standard_price: z.coerce.number().min(0).default(50),
  vip_price: z.coerce.number().min(0).default(120),
});

export const venueFormSchema = z.object({
  name: z.string().min(2, "Venue name is required"),
  address: z.string().min(2, "Address is required"),
  city: z.string().min(2, "City is required"),
  country: z.string().min(2, "Country is required"),
  description: z.string().optional(),
  image_url: z.string().optional(),
});
