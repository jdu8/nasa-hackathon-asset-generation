# generate_story_assets.py

import os
import re
import shutil
from pathlib import Path
from PIL import Image
from io import BytesIO
import google.generativeai as genai

# --- CONFIGURATION ---
# TODO: Add your Gemini API Key here.
# It's recommended to set this as an environment variable for security.
# For example: os.environ.get("GEMINI_API_KEY")
API_KEY = "YOUR_GEMINI_API_KEY"  # 👈 PASTE YOUR GEMINI API KEY HERE

PROMPT_FILE_PATH = "IMAGE_GENERATION_PROMPTS.txt" # Path to your prompts file
OUTPUT_DIR = Path("generated_assets")             # Main output directory
FINAL_DIR = Path("final_images")                  # Where the final approved images go

# --- MODEL CONFIGURATION ---
# We use Imagen 4 for high-quality text-to-image generation as per the docs.
IMAGE_MODEL = 'imagen-4.0-generate-001'

def parse_prompts(file_path):
    """
    Parses the provided text file to extract asset filenames and their short prompts.
    """
    if not Path(file_path).exists():
        print(f"Error: Prompt file not found at '{file_path}'")
        return []

    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Regex to find asset blocks: filename, then the SHORT PROMPT line
    asset_regex = re.compile(r"(\d{3}_[\w_]+\.png)\nSHORT PROMPT: (.*?)\n", re.DOTALL)
    
    matches = asset_regex.findall(content)
    
    prompts = []
    for match in matches:
        asset_name = Path(match[0]).stem # Get filename without extension
        prompt_text = match[1].strip()
        prompts.append({"asset_name": asset_name, "prompt": prompt_text})
        
    print(f"✅ Found {len(prompts)} image prompts to generate.")
    return prompts

def generate_images_with_gemini(prompt: str, image_count: int):
    """
    Calls the Gemini (Imagen) API to generate images.
    Returns a list of image objects.
    """
    print(f"\n🚀 Sending prompt to Gemini: '{prompt}'")
    
    try:
        # Generate the images
        result = genai.generate_images(
            model=IMAGE_MODEL,
            prompt=prompt,
            # Specifies how many images will be generated.
            number_of_images=image_count,
        )
        print("✅ Images received from API.")
        # The result object contains a list of GeneratedImage objects
        return result.generated_images
    except Exception as e:
        print(f"❌ An error occurred during image generation: {e}")
        return []

def main():
    """
    Main function to run the entire generation workflow.
    """
    # Configure the Gemini client with your API key
    try:
        genai.configure(api_key=API_KEY)
    except Exception as e:
        print(f"API Key configuration error: {e}")
        print("Please ensure your API_KEY is set correctly in the script.")
        return

    # Create the main output directories
    OUTPUT_DIR.mkdir(exist_ok=True)
    FINAL_DIR.mkdir(exist_ok=True)
    
    # 1. Parse prompts from the text file
    assets_to_generate = parse_prompts(PROMPT_FILE_PATH)
    if not assets_to_generate:
        return

    # 2. Loop through each asset
    for i, asset in enumerate(assets_to_generate):
        asset_name = asset["asset_name"]
        original_prompt = asset["prompt"]
        current_prompt = original_prompt
        
        print(f"\n--- Starting Asset {i+1}/{len(assets_to_generate)}: {asset_name} ---")

        asset_dir = OUTPUT_DIR / asset_name
        asset_dir.mkdir(exist_ok=True)
        
        generation_attempt = 1
        is_finalized = False

        while not is_finalized:
            gen_dir = asset_dir / f"gen_{generation_attempt}"
            gen_dir.mkdir(exist_ok=True)
            print(f"➡️  Starting generation attempt #{generation_attempt} in '{gen_dir}'")

            # 3. Generate 5 images
            generated_images = generate_images_with_gemini(current_prompt, 5)

            if not generated_images:
                retry = input("Generation failed. (r)etry or (s)kip to next asset? [r/s]: ").lower()
                if retry == 's':
                    break 
                else:
                    continue

            saved_paths = []
            for idx, img in enumerate(generated_images):
                try:
                    # The image data is in the `image_bytes` attribute
                    image_bytes = img.image.image_bytes
                    image = Image.open(BytesIO(image_bytes))
                    save_path = gen_dir / f"{idx + 1}.png"
                    image.save(save_path)
                    saved_paths.append(save_path)
                except Exception as e:
                    print(f"Could not save image {idx+1}. Error: {e}")
            
            print(f"\n✅ Saved {len(saved_paths)} images in '{gen_dir}'. Please review them.")

            # 4. Get user feedback
            while True:
                user_choice = input(
                    "👉 Enter the number of the best image (1-5), or 'r' to regenerate: "
                ).lower()
                
                if user_choice.isdigit() and 1 <= int(user_choice) <= len(saved_paths):
                    selected_index = int(user_choice) - 1
                    chosen_image_path = saved_paths[selected_index]
                    
                    edit_notes = input("💬 Enter edit notes to refine (or press Enter to accept as final): ")
                    
                    if not edit_notes:
                        final_image_path = FINAL_DIR / f"{asset_name}.png"
                        shutil.copy(chosen_image_path, final_image_path)
                        print(f"🎉 Approved! Image saved to '{final_image_path}'.\n")
                        is_finalized = True
                        break
                    else:
                        current_prompt = f"{original_prompt}. Refinement: {edit_notes}"
                        generation_attempt += 1
                        break
                        
                elif user_choice == 'r':
                    print(" regenerating...")
                    generation_attempt += 1
                    break
                else:
                    print("Invalid input. Please enter a number from 1 to 5, or 'r'.")

    print("✨ All assets have been processed. ✨")

if __name__ == "__main__":
    if API_KEY == "YOUR_GEMINI_API_KEY":
        print("🛑 ERROR: Please update the API_KEY in the script before running.")
    else:
        main()