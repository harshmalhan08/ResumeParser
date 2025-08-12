import streamlit as st
from PIL import Image
import pandas as pd
import nltk
import spacy
import base64
import datetime
import io
from pyresparser import ResumeParser
from pdfminer3.layout import LAParams
from pdfminer3.pdfpage import PDFPage
from pdfminer3.pdfinterp import PDFResourceManager, PDFPageInterpreter
from pdfminer3.converter import TextConverter
from streamlit_tags import st_tags
import pymysql
import re

nltk.download('stopwords')
spacy.load('en_core_web_sm')





st.set_page_config(page_title="Smart Resume Analyzer", page_icon='./Logo/SRA_Logo.ico')
#function1
def show_pdf(file_path):
    with open(file_path, "rb") as f:
        base64_pdf = base64.b64encode(f.read()).decode('utf-8')
    pdf_display = f'<iframe src="data:application/pdf;base64,{base64_pdf}" width="700" height="900" type="application/pdf"></iframe>'
    st.markdown(pdf_display, unsafe_allow_html=True)
#function 2
def insert_data(name, email, contact, res_score, timestamp, no_of_pages, reco_field, cand_level, skills, recommended_skills):
    DB_table_name = 'user_data'
    insert_sql = f"""INSERT INTO {DB_table_name}
        (Name, Email_ID, Contact, resume_score, Timestamp, Page_no, Predicted_Field, User_level, Actual_skills, Recommended_skills)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """
    rec_values = (name, email, contact, str(res_score), timestamp, str(no_of_pages), reco_field, cand_level, skills, recommended_skills)
    try:
        cursor.execute(insert_sql, rec_values)
        connection.commit()
        st.success("✅ Resume data saved to database!")  # Confirm in UI for success
    except Exception as e:
        st.error(f"Database save error: {e}")  # Show error in app

#function 3
def pdf_reader(file):
    resource_manager = PDFResourceManager()
    fake_file_handle = io.StringIO()
    converter = TextConverter(resource_manager, fake_file_handle, laparams=LAParams())
    page_interpreter = PDFPageInterpreter(resource_manager, converter)
    with open(file, 'rb') as fh:
        for page in PDFPage.get_pages(fh, caching=True, check_extractable=True):
            page_interpreter.process_page(page)
        text = fake_file_handle.getvalue()
    converter.close()
    fake_file_handle.close()
    return text

st.markdown("<h1 style='text-align: center;'>Smart Resume Analyser - User</h1>", unsafe_allow_html=True)
col1, col2, col3 = st.columns(3)
with col2:
    try:
        img = Image.open('./Logo/logo.png')
        img = img.resize((200, 200))
        st.image(img)
    except Exception:
        st.info("[Logo missing]")



pdf_file = st.file_uploader("**Choose your Resume (.pdf):**", type=["pdf"])
if pdf_file is not None:
    save_image_path = './Uploaded_Resumes/' + pdf_file.name
    with open(save_image_path, "wb") as f:
        f.write(pdf_file.getbuffer())

    st.markdown("---")
    col21, col22 = st.columns([2,3])
    with col21:
        with st.expander("👁️ Show Resume PDF Preview"):
            show_pdf(save_image_path)

    with st.spinner('Parsing resume data and analyzing...'):
        resume_data = ResumeParser(save_image_path).get_extracted_data()

    if resume_data:
        st.header("🎯 Analysis Results")

        # Basic Info
        st.markdown("#### Personal Details")
        base_info_cols = st.columns(4)
        base_info_cols[0].markdown(f"**Name:**<br>{resume_data.get('name','N/A')}", unsafe_allow_html=True)
        base_info_cols[1].markdown(f"**Email:**<br>{resume_data.get('email','N/A')}", unsafe_allow_html=True)
        base_info_cols[2].markdown(f"**Contact:**<br>{resume_data.get('mobile_number','N/A')}", unsafe_allow_html=True)
        base_info_cols[3].metric("Pages", resume_data.get('no_of_pages', 'N/A'))

        # Actual Skills
        st.markdown("### 💡 Actual Skills")
        actual_skills = resume_data.get('skills') or []
        if actual_skills:
            st_tags(
                label="",
                text="",
                value=actual_skills,
                maxtags=25,
                key="skills_tags"
            )
            st.markdown("##### Full Skill List:")
            st.markdown("\n".join([f"- {skill}" for skill in actual_skills]))
        else:
            st.write("No skills detected.")

        # Field and skill mapping
        field_keywords = {
            'Data Science': ['python', 'machine learning', 'data analysis', 'tensorflow', 'keras', 'pandas', 'numpy', 'scikit-learn', 'matplotlib', 'seaborn', 'statistics'],
            'Web Development': ['html', 'css', 'javascript', 'react', 'angular', 'django', 'flask', 'bootstrap', 'node', 'express'],
            'Software Engineering': ['c++', 'java', 'c#', 'git', 'oop', 'data structures', 'algorithms', 'software development', 'debugging'],
            'DevOps': ['docker', 'kubernetes', 'jenkins', 'aws', 'ci/cd', 'terraform', 'ansible'],
            'Database Administration': ['sql', 'mysql', 'postgresql', 'oracle', 'database', 'dbms', 'database management'],
        }
        actual_skills_lower = [skill.lower() for skill in actual_skills]
        matched_field_scores = {field: len(set(actual_skills_lower).intersection(set(map(str.lower, keywords))))
                               for field, keywords in field_keywords.items()}
        predicted_field = max(matched_field_scores, key=matched_field_scores.get) if matched_field_scores else 'Unknown'
        if matched_field_scores.get(predicted_field, 0) == 0:
            predicted_field = 'Unknown'

        st.markdown(f"### 🏷️ Predicted Field:\n**{predicted_field if predicted_field != 'Unknown' else 'Not detected'}**")

        # Recommended skills
        if predicted_field != 'Unknown':
            req_skills = [s.lower() for s in field_keywords[predicted_field]]
            recommended_skills = [skill for skill in req_skills if skill not in actual_skills_lower]
        else:
            recommended_skills = []

        st.markdown("### ✨ Recommended Skills")
        if recommended_skills:
            st_tags(
                label="",
                text="",
                value=[skill.title() for skill in recommended_skills],
                maxtags=25,
                key="recommended_tags"
            )
            st.markdown("##### Full Recommendation List:")
            st.markdown("\n".join([f"- {skill.title()}" for skill in recommended_skills]))
        else:
            st.info("No missing recommended skills found. Great job!")

        # Resume score
        if predicted_field != 'Unknown' and field_keywords[predicted_field]:
            score = int(100 * (len(field_keywords[predicted_field]) - len(recommended_skills)) / len(field_keywords[predicted_field]))
        else:
            score = 0
        st.markdown(f"### ⭐ Resume Score\n#### <span style='color: #36c400; font-size: 24px'>{score}%</span>", unsafe_allow_html=True)

        # Candidate Level
        years_of_exp = None
        exp_keys = ['total_experience', 'experience', 'no_of_years_experience']
        exp_raw = None
        for key in exp_keys:
            if key in resume_data and resume_data[key]:
                exp_raw = resume_data[key]
                break
        if not exp_raw:
            text = pdf_reader(save_image_path)
            match = re.search(r'([5-9]|[1-9][0-9])\+?\s*(years|yrs)', text, re.IGNORECASE)
            if match:
                years_of_exp = float(match.group(1))
        if exp_raw:
            try:
                if isinstance(exp_raw, (int, float)):
                    years_of_exp = float(exp_raw)
                elif isinstance(exp_raw, str):
                    years_found = re.findall(r"\d+\.?\d*", exp_raw)
                    if years_found:
                        years_of_exp = float(years_found[0])
            except Exception:
                years_of_exp = None

        if years_of_exp is not None:
            if years_of_exp >= 5:
                cand_level = "Experienced"
            elif years_of_exp >= 2:
                cand_level = "Intermediate"
            else:
                cand_level = "Fresher"
        else:
            cand_level = "Fresher"

        st.markdown(f"### 🎓 Candidate Level\n**{cand_level}**")

       
      
        st.markdown("---")
        st.caption("Built by: Harsh Malhan and with ❤️ of  Streamlit")

